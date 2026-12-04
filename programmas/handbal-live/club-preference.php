<?php
declare(strict_types=1);
require_once __DIR__ . '/clubee.php';
require_once __DIR__ . '/clubs.php';
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') respond(['error' => 'Gebruik POST om je club te bewaren.'], 405);
// JSON cannot be submitted by a cross-origin HTML form; no CORS access is granted.
if (strtolower(trim(explode(';', $_SERVER['CONTENT_TYPE'] ?? '')[0])) !== 'application/json'
    || ($_SERVER['HTTP_SEC_FETCH_SITE'] ?? '') === 'cross-site') respond(['error' => 'Ongeldige aanvraag.'], 403);
$input = json_decode((string)file_get_contents('php://input', false, null, 0, 2048), true);
$club = $input['club'] ?? null;
if (!is_string($club) || !in_array($club, clubDirectory(), true)) respond(['error' => 'Kies een club uit de lijst.'], 400);
try {
    clubSavePreference($club);
    respond(['club' => $club, 'status' => 'Standaardclub bewaard voor je volgende bezoek.']);
} catch (RuntimeException $error) {
    respond(['error' => $error->getMessage()], 503);
}
