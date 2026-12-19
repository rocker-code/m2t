<?php
// Local HTTP fixture only; not used by the functional sandbox.
header('Content-Type: application/json');
if ($_SERVER['REQUEST_URI'] !== '/graphql' || $_SERVER['REQUEST_METHOD'] !== 'POST') {
    http_response_code(404);
    exit;
}
$request = json_decode(file_get_contents('php://input'), true);
if (!str_contains($request['query'] ?? '', 'storeConfig')) {
    http_response_code(400);
    exit;
}
if (getenv('PROBE_RESPONSE') === 'redirect') {
    header('Location: /graphql');
} elseif (getenv('PROBE_RESPONSE') === 'missing') {
    echo '{"data":{"storeConfig":{}}}';
    exit;
} elseif (getenv('PROBE_RESPONSE') === 'invalid') {
    echo '{"data":null,"errors":[{"message":"not ready"}]}';
    exit;
}
echo '{"data":{"storeConfig":{"store_code":"default"}}}';
