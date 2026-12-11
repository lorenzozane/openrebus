<?php
require __DIR__ . '/../../config.php';

$dataset = read_dataset();
$i = rebus_index($dataset, $_POST['rebus_id'] ?? '');
$row = &$dataset['rebuses'][$i];
if ($row['image'] && is_file(IMAGES . '/' . $row['image']) && !unlink(IMAGES . '/' . $row['image'])) {
    fail('Cannot remove image', 500);
}
$row['image'] = $row['annotator'] = null;
$row['annotated'] = false;
save_dataset($dataset);
