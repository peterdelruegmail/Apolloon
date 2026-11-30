"use strict";
// Remove only the final balanced parenthesized suffix from a displayed team name.
function displayTeamName(value) {
    const name = String(value ?? "").trim().replace(/^HBC\s+(?=Apolloon\s+Spurs\b)/i, "");
    if (!name.endsWith(")")) return name;
    let depth = 0;
    for (let i = name.length - 1; i >= 0; i--) {
        if (name[i] === ")") depth++;
        else if (name[i] === "(" && --depth === 0) return name.slice(0, i).trimEnd();
    }
    return name;
}
