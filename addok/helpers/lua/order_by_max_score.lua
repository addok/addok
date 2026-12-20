-- Order tokens according to their max score in index, then by name (see
-- order_by_frequency.lua).
-- Mainly used when autocompleting a one word search, so
-- documents with a higher importance come first.
local score = {}
for i,k in ipairs(KEYS) do
    score[k] = tonumber(redis.call('ZREVRANGE', k, 0, 1, 'WITHSCORES')[2] or 0)
end
table.sort( KEYS, function (a, b)
    if score[a] ~= score[b] then return score[a] > score[b] end
    return a < b
end)
return KEYS
