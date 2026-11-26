<?php
// Tokenize only explicitly selected autoload inputs; never execute project PHP.
declare(strict_types=1);
try {
    $paths = json_decode(stream_get_contents(STDIN), true, 512, JSON_THROW_ON_ERROR);
    $root = realpath($argv[1] ?? '/project');
    if ($root === false) {
        throw new RuntimeException('source unavailable');
    }
    $inventory = [];
    foreach ($paths as $path) {
        $resolved = realpath($root . '/' . $path);
        if ($resolved === false || !str_starts_with($resolved, $root . '/')) {
            throw new RuntimeException('input escapes source');
        }
        $tokens = token_get_all(file_get_contents($resolved), TOKEN_PARSE);
        $namespace = '';
        $classes = [];
        for ($i = 0; $i < count($tokens); ++$i) {
            $token = $tokens[$i];
            if (!is_array($token)) {
                continue;
            }
            if ($token[0] === T_NAMESPACE) {
                $namespace = '';
                while (isset($tokens[++$i]) && !in_array($tokens[$i], [';', '{'], true)) {
                    if (is_array($tokens[$i]) && in_array($tokens[$i][0], [T_STRING, T_NS_SEPARATOR, T_NAME_QUALIFIED], true)) {
                        $namespace .= $tokens[$i][1];
                    }
                }
            } elseif (in_array($token[0], [T_CLASS, T_INTERFACE, T_TRAIT, T_ENUM], true)) {
                $next = $i + 1;
                while (isset($tokens[$next]) && is_array($tokens[$next])
                    && in_array($tokens[$next][0], [T_WHITESPACE, T_COMMENT, T_DOC_COMMENT], true)) {
                    ++$next;
                }
                if (isset($tokens[$next]) && is_array($tokens[$next]) && $tokens[$next][0] === T_STRING) {
                    $classes[] = ltrim($namespace . '\\' . $tokens[$next][1], '\\');
                }
            }
        }
        sort($classes);
        $inventory[$path] = $classes;
    }
    echo json_encode((object) $inventory, JSON_THROW_ON_ERROR);
} catch (Throwable $error) {
    fwrite(STDERR, json_encode(['failed_path' => $path ?? null], JSON_THROW_ON_ERROR));
    exit(70);
}
