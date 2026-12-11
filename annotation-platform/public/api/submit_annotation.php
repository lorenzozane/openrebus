<?php
require __DIR__ . '/../../config.php';

$input = json_decode(file_get_contents('php://input'), true);
$dataset = read_dataset();
$i = rebus_index($dataset, $input['rebus_id'] ?? '');
$row = &$dataset['rebuses'][$i];
if ($row['annotated']) {
    fail('Already annotated', 409);
}
$prefix = 'data:image/png;base64,';
$image = $input['image_data'] ?? '';
if ($_SERVER['REQUEST_METHOD'] !== 'POST' || !str_starts_with($image, $prefix)) {
    fail('Expected a PNG image');
}
$png = base64_decode(substr($image, strlen($prefix)), true);
if (!$png || !str_starts_with($png, "\x89PNG\r\n\x1a\n")) {
    fail('Invalid PNG');
}
$row['image'] = $row['id'] . '-' . time() . '.png';
if (file_put_contents(IMAGES . '/' . $row['image'], $png) !== strlen($png)) {
    fail('Cannot save image', 500);
}
$row['annotator'] = $_SESSION['user'];
$row['annotated'] = true;
save_dataset($dataset);
