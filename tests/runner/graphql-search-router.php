<?php
header('Content-Type: application/json');
if (getenv('SEARCH_FAULT') === 'http') {
    http_response_code(503);
    echo '{}';
} elseif (str_contains($_SERVER['REQUEST_URI'], '_cat/indices')) {
    echo '[{"index":"m2t_functional_product_1_v1"}]';
} elseif (str_contains($_SERVER['REQUEST_URI'], '_settings')) {
    echo '{"m2t_functional_product_1_v1":{"settings":{"index":{"number_of_shards":"1"}}}}';
} elseif (str_contains($_SERVER['REQUEST_URI'], '_mapping')) {
    $type = getenv('SEARCH_FAULT') === 'mapping' ? 'text' : 'keyword';
    echo json_encode(['m2t_functional_product_1_v1' => ['mappings' => ['properties' => ['sku' => ['type' => $type]]]]]);
} elseif (str_contains($_SERVER['REQUEST_URI'], '_search')) {
    $total = getenv('SEARCH_FAULT') === 'large' ? 10000 : 1;
    echo json_encode(['hits' => ['total' => ['value' => $total], 'hits' => [
        ['_id' => '1', '_source' => ['sku' => getenv('SKU') ?: 'A']],
    ]]]);
} else {
    http_response_code(404);
    echo '{}';
}
