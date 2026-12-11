<?php
require __DIR__ . '/../../config.php';

$input = json_decode(file_get_contents('php://input'), true);
$action = $input['action'] ?? '';
$rows = $input['dataset'] ?? null;
if ($_SERVER['REQUEST_METHOD'] !== 'POST' || !in_array($action, ['extend', 'replace'], true)
    || !is_array($rows) || !$rows) {
    fail('Invalid action or empty dataset');
}

$dataset = read_dataset();
$existing = $action === 'extend' ? array_column($dataset['rebuses'], 'id') : [];
$seen = [];
$new = [];
foreach ($rows as $row) {
    $id = $row['id'] ?? '';
    if (!is_string($id) || !preg_match('/^[a-zA-Z0-9_-]+$/D', $id) || isset($seen[$id])
        || !in_array($row['difficulty'] ?? '', ['1', '2', '3'], true)) {
        fail('Invalid or duplicate ID or invalid difficulty');
    }
    $seen[$id] = true;
    foreach (['prima_lettura', 'seconda_lettura', 'prima_lettura_n', 'seconda_lettura_n'] as $field) {
        if (!is_string($row[$field] ?? null) || trim($row[$field]) === '') {
            fail("Missing $field");
        }
    }
    if (!in_array($id, $existing, true)) {
        $row['image'] = $row['annotator'] = null;
        $row['annotated'] = false;
        $new[] = $row;
    }
}

if ($action === 'replace') {
    if (is_file(DATASET)) {
        $backup = DATA . '/backup-' . date('Ymd-His') . '-' . bin2hex(random_bytes(3));
        if (!mkdir($backup) || !copy(DATASET, $backup . '/rebuses.json')
            || !rename(IMAGES, $backup . '/images')) {
            fail('Cannot back up the previous dataset', 500);
        }
    }
    $dataset['rebuses'] = [];
}
$dataset['rebuses'] = array_merge($dataset['rebuses'], $new);
save_dataset($dataset);
