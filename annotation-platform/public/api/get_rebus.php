<?php
require __DIR__ . '/../../config.php';

$dataset = read_dataset();
$row = $dataset['rebuses'][rebus_index($dataset, $_GET['rebus-id'] ?? '')];
if (isset($_GET['png'])) {
    if (!$row['image'] || !is_file(IMAGES . '/' . $row['image'])) {
        fail('Image not found', 404);
    }
    header('Content-Type: image/png');
    readfile(IMAGES . '/' . $row['image']);
    exit;
}
if ($row['image']) {
    $row['image'] = 'api/get_rebus.php?png=1&rebus-id=' . rawurlencode($row['id']);
}
header('Content-Type: application/json');
echo json_encode($row);
