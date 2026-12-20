<?php
// No request parsing, redirects or destination chosen by the client.
declare(strict_types=1);
pcntl_async_signals(true);
pcntl_signal(SIGCHLD, SIG_IGN);
$listener = stream_socket_server('tcp://0.0.0.0:8080') ?: exit(69);
while ($client = @stream_socket_accept($listener, -1)) {
    if (pcntl_fork() !== 0) {
        fclose($client);
        continue;
    }
    fclose($listener);
    $app = @stream_socket_client('tcp://e2e-http:8080', $errno, $message, 2) ?: exit(1);
    while (true) {
        $read = [$client, $app];
        $write = $except = null;
        if (!stream_select($read, $write, $except, 60)) {
            exit;
        }
        foreach ($read as $input) {
            $output = $input === $app ? $client : $app;
            $data = fread($input, 65536);
            if ($data === '' || $data === false) {
                exit;
            }
            while ($data !== '') {
                $n = fwrite($output, $data);
                if (!$n) {
                    exit;
                }
                $data = substr($data, $n);
            }
        }
    }
}
