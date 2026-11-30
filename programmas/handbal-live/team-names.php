<?php
declare(strict_types=1);
/** Keep original names for matching; shorten only their displayed form. */
function displayTeamName(string $value): string {
    $name = preg_replace('/^HBC\s+(?=Apolloon\s+Spurs\b)/iu', '', trim($value));
    if (!str_ends_with($name, ')')) return $name;
    $depth = 0;
    for ($i = strlen($name) - 1; $i >= 0; $i--) {
        if ($name[$i] === ')') $depth++;
        elseif ($name[$i] === '(' && --$depth === 0) return rtrim(substr($name, 0, $i));
    }
    return $name;
}
