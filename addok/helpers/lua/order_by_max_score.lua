-- Order tokens according to their max score in index, then by name (see
-- order_by_frequency.lua).
-- Mainly used when autocompleting a one word search, so
-- documents with a higher importance come first.
local function bytes_less(a, b)
    local n = math.min(#a, #b)
    for i = 1, n do
        local x, y = string.byte(a, i), string.byte(b, i)
        if x ~= y then return x < y end
    end
    return #a < #b
end
local score = {}
for i,k in ipairs(KEYS) do
    score[k] = tonumber(redis.call('ZREVRANGE', k, 0, 1, 'WITHSCORES')[2] or 0)
end
table.sort( KEYS, function (a, b)
    if score[a] ~= score[b] then return score[a] > score[b] end
    return bytes_less(a, b)
end)
return KEYS
