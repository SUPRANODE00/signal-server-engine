<?php
/**
 * D3M13N 𖤐 CAPSULECRAFT — signal-server-engine bridge config TEMPLATE.
 * By Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT.
 *
 * This file contains PLACEHOLDERS ONLY and is safe in the public repo.
 *
 * Deploy:
 *   1. Rotate the MariaDB password in the IONOS panel first if it was
 *      ever pasted into chat, a screenshot, or any other channel.
 *   2. Copy this file to private/bridge_config.php ABOVE the web root
 *      on IONOS (one level above the folder that serves the domain,
 *      in a private/ directory) so it is never web-accessible.
 *   3. Fill in the real values ONLY in that server-side copy. Never
 *      commit real values to git — this repository is public, and a
 *      "private branch" in a public repo is still public.
 *   4. Upload ionos_api_bridge.php to the web root and test
 *      ?action=health (see README).
 *
 * observe_token: invent a long random value here and use the same value
 * as OBSERVE_TOKEN in the Android bridge environment. Without it,
 * observed events are recorded UNVERIFIED.
 */

declare(strict_types=1);

return [
    'db_host' => 'REPLACE_ME_DB_HOST',
    'db_port' => 3306,
    'db_name' => 'REPLACE_ME_DB_NAME',
    'db_user' => 'REPLACE_ME_DB_USER',
    'db_pass' => 'REPLACE_ME_DB_PASSWORD',
    'observe_token' => 'REPLACE_ME_OBSERVE_TOKEN',
];
