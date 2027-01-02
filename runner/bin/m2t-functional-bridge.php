<?php
declare(strict_types=1);

// The browser has no application network. Neither channel reads a peer
// address from its client. Each connection is bounded and single-use.
$store = $argv[1] === 'store';
$local = $store ? 'unix:///m2t/channels/io/store' : 'tcp://127.0.0.1:9515';
$peer = $store ? 'tcp://m2t.test:8080' : 'unix:///m2t/channels/io/driver';
$server = stream_socket_server($local);
if (!$server) {
    exit(69);
}
$children = 0;
while (true) {
    while ($children && pcntl_wait($status, $children >= 16 ? 0 : WNOHANG) > 0) {
        --$children;
    }
    $client = @stream_socket_accept($server, 120);
    if (!$client) {
        continue;
    }
    $pid = pcntl_fork();
    if ($pid === -1) {
        exit(69);
    }
    if ($pid) {
        ++$children;
        fclose($client);
        continue;
    }
    fclose($server);
    pcntl_alarm(50);
    $remote = stream_socket_client($peer, timeout: 5);
    if (!$remote) {
        exit(69);
    }
    while (true) {
        $read = [$client, $remote];
        $write = $except = null;
        if (!stream_select($read, $write, $except, 40)) {
            exit;
        }
        foreach ($read as $from) {
            $to = $from === $remote ? $client : $remote;
            $data = fread($from, 65536);
            if (!$data) {
                exit;
            }
            while ($data !== '') {
                $n = fwrite($to, $data);
                if (!$n) {
                    exit;
                }
                $data = substr($data, $n);
            }
        }
    }
}
