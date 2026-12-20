-- Order tokens according to their frequency, then by name, so that tokens
-- of equal frequency always come in the same order (table.sort is not
-- stable, and KEYS come from a set).
local frequency = {}
for i,k in ipairs(KEYS) do
    frequency[k] = redis.call('ZCARD', k)
end
table.sort( KEYS, function (a, b)
    if frequency[a] ~= frequency[b] then return frequency[a] > frequency[b] end
    return a < b
end)
return KEYS
