<?php
declare(strict_types=1);

function refuse(): never
{
    http_response_code(404);
    exit;
}

$path = explode('?', $_SERVER['REQUEST_URI'], 2)[0];
if ($_SERVER['HTTP_HOST'] !== 'm2t.test:8080' || $_SERVER['REQUEST_METHOD'] !== 'GET'
    || !preg_match('~^/[A-Za-z0-9_./-]*$~D', $path) || str_contains($path, '/.')
    || str_contains($path, '//') || preg_match('~\.(?:php\d*|phtml|phar)(?:/|$)~i', $path)) {
    refuse();
}
$pub = '/app/src/pub';
$routes = json_decode((string)getenv('M2T_BACKEND_ROUTES'), true);
if (!is_array($routes) || array_keys($routes) !== [0, 1]) {
    refuse();
}
// A store code can precede the backend route. Check every navigation,
// including requests following a storefront redirect, before dispatch.
$segments = explode('/', strtolower($path));
foreach (['admin', 'backend', ...$routes] as $route) {
    if (!is_string($route) || !preg_match('~^[A-Za-z0-9_.-]+$~D', $route)
        || in_array(strtolower($route), $segments, true)) {
        header('X-M2T-Denied: 1');
        refuse();
    }
}
if (preg_match('~^/(static|media)/~', $path, $match)) {
    $types = ['js'=>'application/javascript', 'css'=>'text/css', 'png'=>'image/png', 'jpg'=>'image/jpeg',
        'jpeg'=>'image/jpeg', 'gif'=>'image/gif', 'webp'=>'image/webp', 'svg'=>'image/svg+xml',
        'woff'=>'font/woff', 'woff2'=>'font/woff2', 'ico'=>'image/x-icon'];
    $ext = strtolower(pathinfo($path, PATHINFO_EXTENSION));
    if (!isset($types[$ext])) {
        refuse();
    }
    $file = $pub.preg_replace('~^/static/version\d+/~', '/static/', $path);
    for ($part = $file; $part !== $pub; $part = dirname($part)) {
        if (is_link($part)) {
            refuse();
        }
    }
    if (is_file($file) && realpath($file) === $file) {
        header('Content-Type: '.$types[$ext]);
        header('X-Content-Type-Options: nosniff');
        readfile($file);
        exit;
    }
    if ($match[1] !== 'static' || !str_starts_with($file, "$pub/static/frontend/")) {
        refuse();
    }
    $_GET = ['resource'=>substr($file, strlen("$pub/static/"))];
    require_once "$pub/static.php";
    exit;
}
if (preg_match('~^/(rest|soap|graphql|setup|customer|checkout)(/|$)~i', $path)) {
    refuse();
}
require_once "$pub/index.php";
