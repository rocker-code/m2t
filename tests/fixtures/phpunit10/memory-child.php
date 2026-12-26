<?php
declare(strict_types=1);

if (getenv('M2T_PHP_MEMORY_OBSERVER') !== false) {
    exit(78);
}
str_repeat('x', 32 * 1024 * 1024);
