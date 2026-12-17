<?php
/**
 * D3M13N 𖤐 CAPSULECRAFT — signal-server-engine IONOS MariaDB bridge.
 * By Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT.
 *
 * Runs on the IONOS webspace itself, so it reaches MariaDB internally
 * (IONOS blocks external database connections; a cloud daemon cannot).
 * It exposes the same ledger contract as the Python daemon:
 *   GET  ?action=health        status / total_events / tip prefix
 *   GET  ?action=ledger&limit=N
 *   GET  ?action=verify-chain  recompute the SHA-256 hash chain
 *   POST ?action=observe       append a locally observed device state
 *
 * Safeguards (same as the daemon):
 * - connection_verified is recorded true ONLY when the server-side
 *   observe_token from the private config matches the request header
 *   (X-Capsulecraft-Token or X-Observe-Token) AND the body claims true.
 *   Otherwise the event is ANDROID_TELECOM_OBSERVER_UNVERIFIED.
 *   A missing/wrong token never rejects the event (no 401).
 * - external_actions_enabled is always false. This bridge records and
 *   reads events only; it places no calls and contacts no carrier.
 * - No credentials live in this file or in git. Real values go ONLY in
 *   private/bridge_config.php ABOVE the web root on IONOS (see
 *   bridge_config.example.php). Rotate any password that was ever
 *   pasted into chat before putting the new one in that config.
 */

declare(strict_types=1);

const RECORD_FIELDS = [
    'event_id', 'node_id', 'rotation', 'session_id', 'event', 'state',
    'timestamp_utc', 'monotonic_sec', 'source', 'duration_seconds',
    'latency_ms', 'jitter_ms', 'packet_loss_pct', 'connection_verified',
    'external_actions_enabled',
];
const FLOAT_FIELDS = [
    'monotonic_sec', 'duration_seconds', 'latency_ms', 'jitter_ms',
    'packet_loss_pct',
];
const BOOL_FIELDS = ['connection_verified', 'external_actions_enabled'];
const CALL_STATES = [
    'IDLE', 'DIALING', 'RINGING', 'CONNECTING', 'ACTIVE', 'HOLD',
    'DISCONNECTED', 'FAILED',
];
const ALLOWED_ORIGIN = 'https://supranode00.github.io';

// ---------------------------------------------------------------- CORS ---
$origin = $_SERVER['HTTP_ORIGIN'] ?? '';
if ($origin === ALLOWED_ORIGIN) {
    header('Access-Control-Allow-Origin: ' . ALLOWED_ORIGIN);
    header('Vary: Origin');
}
header('Access-Control-Allow-Methods: GET, POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type, X-Capsulecraft-Token, X-Observe-Token');
header('Content-Type: application/json; charset=UTF-8');

if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'OPTIONS') {
    http_response_code(204);
    exit;
}

function respond(array $payload, int $status = 200): void
{
    http_response_code($status);
    echo json_encode($payload, JSON_PRESERVE_ZERO_FRACTION);
    exit;
}

// ------------------------------------------------- Python JSON encoding ---
/**
 * Reproduce Python json.dumps(value, sort_keys=True) byte-for-byte for the
 * flat ledger record: separators ', ' and ': ', ensure_ascii escaping,
 * True/False/null spelled true/false/null, and float repr formatting
 * (0.0 stays "0.0", never "0"). The daemon hashes that exact string, so
 * this bridge must hash the identical bytes or verification would fail.
 */
function python_json_encode($value): string
{
    if ($value === null) {
        return 'null';
    }
    if (is_bool($value)) {
        return $value ? 'true' : 'false';
    }
    if (is_int($value)) {
        return (string)$value;
    }
    if (is_float($value)) {
        return python_json_float($value);
    }
    if (is_string($value)) {
        return python_json_string($value);
    }
    if (is_array($value)) {
        if ($value === []) {
            return '[]';
        }
        $isList = array_keys($value) === range(0, count($value) - 1);
        if ($isList) {
            $parts = array_map('python_json_encode', $value);
            return '[' . implode(', ', $parts) . ']';
        }
        ksort($value, SORT_STRING);
        $parts = [];
        foreach ($value as $k => $v) {
            $parts[] = python_json_string((string)$k) . ': ' . python_json_encode($v);
        }
        return '{' . implode(', ', $parts) . '}';
    }
    return 'null';
}

function python_json_float(float $value): string
{
    if (is_nan($value) || is_infinite($value)) {
        return 'null'; // never occurs for bounded ledger values
    }
    // PHP >= 7.1 json_encode uses serialize_precision=-1: shortest
    // round-trip decimal, matching Python repr for these magnitudes.
    $encoded = json_encode($value);
    if ($encoded === false) {
        return '0.0';
    }
    if (stripos($encoded, 'e') !== false) {
        // PHP: 1.0e+16 / 1.5e-7  ->  Python repr: 1e+16 / 1.5e-07
        [$mantissa, $exponent] = explode('e', str_replace('E', 'e', $encoded), 2);
        if (str_ends_with($mantissa, '.0')) {
            $mantissa = substr($mantissa, 0, -2);
        }
        $sign = '+';
        if (str_starts_with($exponent, '-') || str_starts_with($exponent, '+')) {
            $sign = $exponent[0];
            $exponent = substr($exponent, 1);
        }
        return $mantissa . 'e' . $sign . str_pad($exponent, 2, '0', STR_PAD_LEFT);
    }
    if (!str_contains($encoded, '.')) {
        $encoded .= '.0'; // Python repr(0.0) == "0.0", not "0"
    }
    return $encoded;
}

function python_json_string(string $value): string
{
    $out = '"';
    $len = strlen($value);
    for ($i = 0; $i < $len;) {
        $byte = ord($value[$i]);
        // Decode one UTF-8 code point (invalid bytes fall through as-is;
        // ledger strings are ASCII identifiers/timestamps by validation).
        if ($byte < 0x80) {
            $cp = $byte;
            $i += 1;
        } elseif (($byte & 0xE0) === 0xC0 && $i + 1 < $len) {
            $cp = (($byte & 0x1F) << 6) | (ord($value[$i + 1]) & 0x3F);
            $i += 2;
        } elseif (($byte & 0xF0) === 0xE0 && $i + 2 < $len) {
            $cp = (($byte & 0x0F) << 12)
                | ((ord($value[$i + 1]) & 0x3F) << 6)
                | (ord($value[$i + 2]) & 0x3F);
            $i += 3;
        } elseif (($byte & 0xF8) === 0xF0 && $i + 3 < $len) {
            $cp = (($byte & 0x07) << 18)
                | ((ord($value[$i + 1]) & 0x3F) << 12)
                | ((ord($value[$i + 2]) & 0x3F) << 6)
                | (ord($value[$i + 3]) & 0x3F);
            $i += 4;
        } else {
            $cp = $byte;
            $i += 1;
        }
        switch ($cp) {
            case 0x22: $out .= '\\"'; break;
            case 0x5C: $out .= '\\\\'; break;
            case 0x08: $out .= '\\b'; break;
            case 0x09: $out .= '\\t'; break;
            case 0x0A: $out .= '\\n'; break;
            case 0x0C: $out .= '\\f'; break;
            case 0x0D: $out .= '\\r'; break;
            default:
                if ($cp >= 0x20 && $cp < 0x7F) {
                    $out .= chr($cp);
                } elseif ($cp <= 0xFFFF) {
                    $out .= sprintf('\\u%04x', $cp);
                } else {
                    $cp -= 0x10000;
                    $out .= sprintf(
                        '\\u%04x\\u%04x',
                        0xD800 + ($cp >> 10),
                        0xDC00 + ($cp & 0x3FF)
                    );
                }
        }
    }
    return $out . '"';
}

// ------------------------------------------------------------- config ---
function load_config(): ?array
{
    $config = [];
    // Production location: ABOVE the web root, never web-accessible.
    $candidates = [
        dirname(__DIR__) . '/private/bridge_config.php',
        // Fallback for local testing only. In production the config MUST
        // live above the web root; a config beside this script could be
        // exposed by a misconfigured server.
        __DIR__ . '/bridge_config.php',
    ];
    foreach ($candidates as $path) {
        if (is_file($path)) {
            $loaded = require $path;
            if (is_array($loaded)) {
                $config = $loaded;
            }
            break;
        }
    }
    // Environment overrides (host secret store / server env), if present.
    $envMap = [
        'db_host' => 'BRIDGE_DB_HOST',
        'db_port' => 'BRIDGE_DB_PORT',
        'db_name' => 'BRIDGE_DB_NAME',
        'db_user' => 'BRIDGE_DB_USER',
        'db_pass' => 'BRIDGE_DB_PASS',
        'observe_token' => 'BRIDGE_OBSERVE_TOKEN',
    ];
    foreach ($envMap as $key => $envName) {
        $value = getenv($envName);
        if ($value !== false && $value !== '') {
            $config[$key] = $value;
        }
    }
    if (($config['observe_token'] ?? '') === '') {
        $token = getenv('OBSERVE_TOKEN');
        if ($token !== false && $token !== '') {
            $config['observe_token'] = $token;
        }
    }
    foreach (['db_host', 'db_name', 'db_user', 'db_pass'] as $required) {
        $value = (string)($config[$required] ?? '');
        if ($value === '' || str_contains($value, 'REPLACE_ME')) {
            return null; // missing/placeholder: UNCONFIGURED, no details
        }
    }
    $config['db_port'] = (int)($config['db_port'] ?? 3306);
    $config['observe_token'] = (string)($config['observe_token'] ?? '');
    if (str_contains($config['observe_token'], 'REPLACE_ME')) {
        // A leftover template token is public knowledge; treat as unset
        // so nothing can be recorded as verified with it.
        $config['observe_token'] = '';
    }
    return $config;
}

function connect(array $config): PDO
{
    $dsn = sprintf(
        'mysql:host=%s;port=%d;dbname=%s;charset=utf8mb4',
        $config['db_host'],
        $config['db_port'],
        $config['db_name']
    );
    $pdo = new PDO($dsn, $config['db_user'], $config['db_pass'], [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        PDO::ATTR_EMULATE_PREPARES => false,
        PDO::ATTR_STRINGIFY_FETCHES => false,
    ]);
    // Same columns as api/storage_ledger.py, incl. external_actions_enabled.
    $pdo->exec(
        'CREATE TABLE IF NOT EXISTS call_events (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            event_id VARCHAR(32) UNIQUE NOT NULL,
            node_id VARCHAR(64) NOT NULL,
            rotation VARCHAR(64) NOT NULL,
            session_id VARCHAR(64) NOT NULL,
            event VARCHAR(64) NOT NULL,
            state VARCHAR(32) NOT NULL,
            timestamp_utc VARCHAR(40) NOT NULL,
            monotonic_sec DOUBLE NOT NULL,
            source VARCHAR(96) NOT NULL,
            duration_seconds DOUBLE NOT NULL,
            latency_ms DOUBLE NOT NULL,
            jitter_ms DOUBLE NOT NULL,
            packet_loss_pct DOUBLE NOT NULL,
            connection_verified TINYINT(1) NOT NULL,
            external_actions_enabled TINYINT(1) NOT NULL,
            sha256_chain CHAR(64) NOT NULL
        ) ENGINE=InnoDB'
    );
    return $pdo;
}

function normalize_record(array $row): array
{
    $record = [];
    foreach (RECORD_FIELDS as $field) {
        $value = $row[$field] ?? null;
        if (in_array($field, BOOL_FIELDS, true)) {
            $value = (int)$value !== 0;
        } elseif (in_array($field, FLOAT_FIELDS, true)) {
            $value = (float)$value;
        } else {
            $value = (string)$value;
        }
        $record[$field] = $value;
    }
    $record['sha256_chain'] = (string)($row['sha256_chain'] ?? '');
    return $record;
}

function counter_from_event_id(string $eventId): int
{
    return preg_match('/(\d+)$/', $eventId, $m) ? (int)$m[1] : 0;
}

// -------------------------------------------------------------- actions ---
function action_health(PDO $pdo): void
{
    $count = (int)$pdo->query('SELECT COUNT(*) FROM call_events')->fetchColumn();
    $tip = $pdo->query(
        'SELECT sha256_chain FROM call_events ORDER BY id DESC LIMIT 1'
    )->fetchColumn();
    respond([
        'status' => 'OPERATIONAL',
        'service' => 'D3M13N CAPSULECRAFT signal-server-engine ionos bridge',
        'storage_backend' => 'mariadb',
        'total_events' => $count,
        'tip_hash' => substr(is_string($tip) ? $tip : str_repeat('0', 64), 0, 16),
        'external_actions_enabled' => false,
    ]);
}

function action_ledger(PDO $pdo): void
{
    $limit = isset($_GET['limit']) ? (int)$_GET['limit'] : 25;
    $limit = max(1, min(100, $limit));
    $columns = implode(', ', array_merge(RECORD_FIELDS, ['sha256_chain']));
    $stmt = $pdo->prepare(
        "SELECT $columns FROM call_events ORDER BY id DESC LIMIT :limit"
    );
    $stmt->bindValue(':limit', $limit, PDO::PARAM_INT);
    $stmt->execute();
    $events = array_map('normalize_record', $stmt->fetchAll());
    respond(['events' => $events]);
}

function action_verify_chain(PDO $pdo): void
{
    $columns = implode(', ', array_merge(RECORD_FIELDS, ['sha256_chain']));
    $rows = $pdo->query(
        "SELECT $columns FROM call_events ORDER BY id ASC"
    )->fetchAll();
    $prevHash = str_repeat('0', 64);
    foreach ($rows as $idx => $row) {
        $record = normalize_record($row);
        $payload = [];
        foreach (RECORD_FIELDS as $field) {
            $payload[$field] = $record[$field];
        }
        $expected = hash('sha256', python_json_encode($payload) . $prevHash);
        if (!hash_equals($expected, $record['sha256_chain'])) {
            respond([
                'valid' => false,
                'verified_records' => $idx,
                'broken_at_row' => $idx + 1,
                'broken_at_event_id' => $record['event_id'],
                'expected_hash' => $expected,
                'stored_hash' => $record['sha256_chain'],
                'tip_hash' => $prevHash,
                'storage_backend' => 'mariadb',
                'external_actions_enabled' => false,
            ]);
        }
        $prevHash = $expected;
    }
    respond([
        'valid' => true,
        'verified_records' => count($rows),
        'tip_hash' => $prevHash,
        'storage_backend' => 'mariadb',
        'external_actions_enabled' => false,
    ]);
}

function action_observe(PDO $pdo, array $config): void
{
    $raw = file_get_contents('php://input');
    $body = json_decode(is_string($raw) ? $raw : '', true);
    if (!is_array($body)) {
        respond(['status' => 'ERROR', 'detail' => 'invalid JSON body'], 422);
    }
    $nodeId = (string)($body['node_id'] ?? 'ANDROID-EDGE-01');
    $state = strtoupper((string)($body['state'] ?? ''));
    $latency = $body['latency_ms'] ?? 0.0;
    if (!preg_match('/^[A-Za-z0-9._-]{1,64}$/', $nodeId)
        || !in_array($state, CALL_STATES, true)
        || !is_numeric($latency)
        || (float)$latency < 0.0
        || (float)$latency > 60000.0
    ) {
        respond(['status' => 'ERROR', 'detail' => 'invalid observed event'], 422);
    }
    $latency = round((float)$latency, 2);

    // Verified only with the server-side token; never self-asserted.
    $presented = $_SERVER['HTTP_X_CAPSULECRAFT_TOKEN']
        ?? $_SERVER['HTTP_X_OBSERVE_TOKEN']
        ?? '';
    $configured = $config['observe_token'];
    $tokenOk = $configured !== ''
        && is_string($presented)
        && $presented !== ''
        && hash_equals($configured, $presented);
    $verified = $tokenOk && ($body['connection_verified'] ?? false) === true;

    // Serialize appends so the hash chain can never fork: advisory lock
    // plus a transaction around read-tip -> hash -> insert.
    $lock = $pdo->prepare("SELECT GET_LOCK('capsulecraft_call_events', 5)");
    $lock->execute();
    if ((int)$lock->fetchColumn() !== 1) {
        respond(['status' => 'ERROR', 'detail' => 'ledger busy'], 503);
    }
    try {
        $pdo->beginTransaction();
        $columns = implode(', ', array_merge(RECORD_FIELDS, ['sha256_chain']));
        $last = $pdo->query(
            "SELECT event_id, sha256_chain FROM call_events
             ORDER BY id DESC LIMIT 1 FOR UPDATE"
        )->fetch();
        $prevHash = $last ? (string)$last['sha256_chain'] : str_repeat('0', 64);
        $counter = ($last ? counter_from_event_id((string)$last['event_id']) : 0) + 1;

        $now = microtime(true);
        $record = [
            'event_id' => sprintf('CALL-%06d', $counter),
            'node_id' => $nodeId,
            'rotation' => 'DEVICE_OBSERVER',
            'session_id' => 'SESSION-' . strtoupper(bin2hex(random_bytes(3))),
            'event' => 'CALL_' . $state,
            'state' => $state,
            'timestamp_utc' => gmdate('Y-m-d\TH:i:s.', (int)$now)
                . sprintf('%03dZ', (int)floor(($now - floor($now)) * 1000)),
            // Server epoch seconds (rounded 4). Unlike the daemon's
            // process-monotonic clock this is wall-clock based; see README.
            'monotonic_sec' => round($now, 4),
            'source' => $verified
                ? 'ANDROID_TELECOM_OBSERVER'
                : 'ANDROID_TELECOM_OBSERVER_UNVERIFIED',
            'duration_seconds' => 0.0,
            'latency_ms' => $latency,
            'jitter_ms' => round($latency * 0.14, 2),
            'packet_loss_pct' => 0.0,
            'connection_verified' => $verified,
            'external_actions_enabled' => false,
        ];
        $record['sha256_chain'] = hash(
            'sha256',
            python_json_encode($record) . $prevHash
        );

        $placeholders = implode(', ', array_fill(0, count(RECORD_FIELDS) + 1, '?'));
        $stmt = $pdo->prepare(
            "INSERT INTO call_events ($columns) VALUES ($placeholders)"
        );
        $values = [];
        foreach (RECORD_FIELDS as $field) {
            $value = $record[$field];
            $values[] = is_bool($value) ? ($value ? 1 : 0) : $value;
        }
        $values[] = $record['sha256_chain'];
        $stmt->execute($values);
        $pdo->commit();
    } catch (Throwable $e) {
        if ($pdo->inTransaction()) {
            $pdo->rollBack();
        }
        throw $e;
    } finally {
        $release = $pdo->prepare("SELECT RELEASE_LOCK('capsulecraft_call_events')");
        $release->execute();
    }
    respond($record);
}

// ----------------------------------------------------------------- main ---
$config = load_config();
if ($config === null) {
    respond(['status' => 'UNCONFIGURED'], 503);
}

$action = (string)($_GET['action'] ?? 'health');
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
try {
    $pdo = connect($config);
    switch ($action) {
        case 'health':
            if ($method !== 'GET') {
                respond(['status' => 'ERROR', 'detail' => 'method not allowed'], 405);
            }
            action_health($pdo);
            break;
        case 'ledger':
            if ($method !== 'GET') {
                respond(['status' => 'ERROR', 'detail' => 'method not allowed'], 405);
            }
            action_ledger($pdo);
            break;
        case 'verify-chain':
            if ($method !== 'GET') {
                respond(['status' => 'ERROR', 'detail' => 'method not allowed'], 405);
            }
            action_verify_chain($pdo);
            break;
        case 'observe':
            if ($method !== 'POST') {
                respond(['status' => 'ERROR', 'detail' => 'method not allowed'], 405);
            }
            action_observe($pdo, $config);
            break;
        default:
            respond(['status' => 'ERROR', 'detail' => 'unknown action'], 404);
    }
} catch (Throwable $e) {
    // Generic failure only: never leak host/db/user or driver messages.
    respond(['status' => 'ERROR', 'detail' => 'bridge error'], 500);
}
