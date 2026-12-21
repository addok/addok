-- Order tokens according to their frequency, then by name, so that tokens
-- of equal frequency always come in the same order (table.sort is not
-- stable, and KEYS come from a set). Names are compared byte by byte: Lua's
-- string comparison follows the locale of the Redis server.
local function bytes_less(a, b)
    local n = math.min(#a, #b)
    for i = 1, n do
        local x, y = string.byte(a, i), string.byte(b, i)
        if x ~= y then return x < y end
    end
    return #a < #b
end
local frequency = {}
for i,k in ipairs(KEYS) do
    frequency[k] = redis.call('ZCARD', k)
end
table.sort( KEYS, function (a, b)
    if frequency[a] ~= frequency[b] then return frequency[a] > frequency[b] end
    return bytes_less(a, b)
end)
return KEYS
