<?php
declare(strict_types=1);

header("Content-Type: application/json; charset=UTF-8");
header("Vary: Origin");

function respond(int $status, array $payload): void
{
    http_response_code($status);
    echo json_encode($payload, JSON_UNESCAPED_SLASHES);
    exit;
}

$allowedOrigins = array_filter(array_map(
    "trim",
    explode(
        ",",
        getenv("CORS_ORIGINS")
            ?: "https://supranode00.github.io"
    )
));
$origin = $_SERVER["HTTP_ORIGIN"] ?? "";
if ($origin !== "") {
    if (!in_array($origin, $allowedOrigins, true)) {
        respond(403, ["status" => "ERROR", "detail" => "Origin not allowed"]);
    }
    header("Access-Control-Allow-Origin: " . $origin);
}

if (($_SERVER["REQUEST_METHOD"] ?? "GET") === "OPTIONS") {
    header("Access-Control-Allow-Methods: GET, OPTIONS");
    header("Access-Control-Allow-Headers: Content-Type, X-Capsulecraft-Token");
    http_response_code(204);
    exit;
}

if (($_SERVER["REQUEST_METHOD"] ?? "GET") !== "GET") {
    header("Allow: GET, OPTIONS");
    respond(405, ["status" => "ERROR", "detail" => "Method not allowed"]);
}

$bridgeToken = getenv("IONOS_BRIDGE_TOKEN");
$providedToken = $_SERVER["HTTP_X_CAPSULECRAFT_TOKEN"] ?? "";
if ($bridgeToken === false || $bridgeToken === "") {
    respond(500, ["status" => "ERROR", "detail" => "Bridge is not configured"]);
}
if ($providedToken === "" || !hash_equals($bridgeToken, $providedToken)) {
    respond(401, ["status" => "ERROR", "detail" => "Unauthorized"]);
}

$host = getenv("MARIADB_HOST");
$database = getenv("MARIADB_DATABASE");
$user = getenv("MARIADB_USER");
$password = getenv("MARIADB_PASS");
$portValue = getenv("MARIADB_PORT") ?: "3306";
$port = filter_var($portValue, FILTER_VALIDATE_INT);
if (
    !extension_loaded("mysqli")
    || $host === false || $host === ""
    || $database === false || $database === ""
    || $user === false || $user === ""
    || $password === false || $password === ""
    || $port === false || $port < 1 || $port > 65535
) {
    respond(500, ["status" => "ERROR", "detail" => "Bridge is not configured"]);
}

mysqli_report(MYSQLI_REPORT_ERROR | MYSQLI_REPORT_STRICT);
try {
    $mysqli = new mysqli($host, $user, $password, $database, $port);
    $mysqli->set_charset("utf8mb4");

    $action = $_GET["action"] ?? "ledger";
    if ($action === "health") {
        $result = $mysqli->query("SELECT COUNT(*) AS total FROM call_events");
        $row = $result->fetch_assoc();
        $mysqli->close();
        respond(200, [
            "status" => "OPERATIONAL",
            "total_events" => (int)$row["total"],
        ]);
    }
    if ($action !== "ledger") {
        $mysqli->close();
        respond(400, ["status" => "ERROR", "detail" => "Unknown action"]);
    }

    $limitValue = $_GET["limit"] ?? "25";
    $limit = filter_var($limitValue, FILTER_VALIDATE_INT);
    if ($limit === false || $limit < 1 || $limit > 100) {
        $mysqli->close();
        respond(400, ["status" => "ERROR", "detail" => "Limit must be between 1 and 100"]);
    }

    $stmt = $mysqli->prepare(
        "SELECT event_id, node_id, rotation, session_id, event, state, "
        . "timestamp_utc, monotonic_sec, source, duration_seconds, latency_ms, "
        . "jitter_ms, packet_loss_pct, connection_verified, "
        . "external_actions_enabled, sha256_chain "
        . "FROM call_events ORDER BY id DESC LIMIT ?"
    );
    $stmt->bind_param("i", $limit);
    $stmt->execute();
    $stmt->bind_result(
        $eventId,
        $nodeId,
        $rotation,
        $sessionId,
        $event,
        $state,
        $timestampUtc,
        $monotonicSec,
        $source,
        $durationSeconds,
        $latencyMs,
        $jitterMs,
        $packetLossPct,
        $connectionVerified,
        $externalActionsEnabled,
        $sha256Chain
    );
    $events = [];
    while ($stmt->fetch()) {
        $events[] = [
            "event_id" => $eventId,
            "node_id" => $nodeId,
            "rotation" => $rotation,
            "session_id" => $sessionId,
            "event" => $event,
            "state" => $state,
            "timestamp_utc" => $timestampUtc,
            "monotonic_sec" => (float)$monotonicSec,
            "source" => $source,
            "duration_seconds" => (float)$durationSeconds,
            "latency_ms" => (float)$latencyMs,
            "jitter_ms" => (float)$jitterMs,
            "packet_loss_pct" => (float)$packetLossPct,
            "connection_verified" => (bool)$connectionVerified,
            "external_actions_enabled" => (bool)$externalActionsEnabled,
            "sha256_chain" => $sha256Chain,
        ];
    }
    $stmt->close();
    $mysqli->close();
    respond(200, ["events" => $events]);
} catch (mysqli_sql_exception $exception) {
    respond(500, ["status" => "ERROR", "detail" => "MariaDB request failed"]);
}
