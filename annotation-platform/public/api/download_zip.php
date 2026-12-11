<?php
require __DIR__ . '/../../config.php';

if (!class_exists('ZipArchive')) {
    fail('Enable the PHP zip extension', 500);
}
$dataset = read_dataset();
$path = tempnam(sys_get_temp_dir(), 'rebuses-');
if (!$path) {
    fail('Cannot create temporary file', 500);
}
register_shutdown_function(static fn() => unlink($path));
$zip = new ZipArchive();
if ($zip->open($path, ZipArchive::OVERWRITE) !== true) {
    fail('Cannot create ZIP', 500);
}
$zip->addFromString('rebuses.json', json_encode($dataset, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE));
$zip->addEmptyDir('images');
foreach ($dataset['rebuses'] as $row) {
    $name = $row['image'];
    if ($name && !$zip->addFile(IMAGES . '/' . $name, 'images/' . $name)) {
        fail('Cannot add image to ZIP', 500);
    }
}
if (!$zip->close()) {
    fail('Cannot finish ZIP', 500);
}
header('Content-Type: application/zip');
header('Content-Disposition: attachment; filename="rebuses-export.zip"');
readfile($path);
