<?php
session_start();
if (empty($_SESSION['authenticated'])) {
    if (str_contains($_SERVER['SCRIPT_NAME'], '/api/')) {
        fail('Login required', 401);
    }
    header('Location: login.php');
    exit;
}

const DATA = __DIR__ . '/data';
const IMAGES = DATA . '/images';
const DATASET = DATA . '/rebuses.json';

function fail(string $message, int $status = 400): never {
    http_response_code($status);
    header('Content-Type: application/json');
    exit(json_encode(['success' => false, 'message' => $message]));
}

if (!is_dir(IMAGES) && !mkdir(IMAGES, 0755, true) && !is_dir(IMAGES)) {
    fail('Cannot create data/images', 500);
}

// Hold the lock across the entire read/update cycle, including backups.
$lock = fopen(DATA . '/dataset.lock', 'c');
if (!$lock || !flock($lock, $_SERVER['REQUEST_METHOD'] === 'POST' ? LOCK_EX : LOCK_SH)) {
    fail('Cannot lock dataset', 500);
}

function read_dataset(): array {
    if (!is_file(DATASET)) {
        return ['rebuses' => []];
    }
    $dataset = json_decode(file_get_contents(DATASET), true);
    if (!is_array($dataset['rebuses'] ?? null)) {
        fail('Cannot read dataset', 500);
    }
    return $dataset;
}

function save_dataset(array $dataset): never {
    $json = json_encode($dataset, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE);
    if (!$json || file_put_contents(DATASET . '.tmp', $json) !== strlen($json)
        || !rename(DATASET . '.tmp', DATASET)) {
        fail('Cannot save dataset', 500);
    }
    header('Content-Type: application/json');
    exit(json_encode(['success' => true]));
}

function rebus_index(array $dataset, string $id): int {
    $index = array_search($id, array_column($dataset['rebuses'], 'id'), true);
    if ($index === false) {
        fail('Rebus not found', 404);
    }
    return $index;
}
