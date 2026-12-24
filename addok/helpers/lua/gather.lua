-- Store the documents that have all the words and one of the completions, with
-- their best score. Most completions are rare words: take the rarest first, up
-- to a number of documents, and leave the others to the caller.
-- KEYS are the words and the filters, then the completions (among the ones of
-- the same size, the first ones are taken first).
-- Args are:
-- - the key to store the documents in
-- - the number of words and filters
-- - the number of documents to read at most
-- Return the number of documents stored, then the completions left.
local dest, words, budget = ARGV[1], tonumber(ARGV[2]), tonumber(ARGV[3])
local CHUNK = 1000  -- Lua cannot unpack more than a few thousand keys.

local completions = {}
for position = words + 1, #KEYS do
    local key = KEYS[position]
    completions[position - words] = {key = key, position = position, size = redis.call('ZCARD', key)}
end
table.sort(completions, function (a, b)
    if a.size ~= b.size then return a.size < b.size end
    return a.position < b.position
end)

local sources, tmp, left = {}, {}, {}
for _, completion in ipairs(completions) do
    local key = completion.key
    budget = budget - completion.size
    if budget < 0 then
        left[#left + 1] = key
    elseif words == 0 then
        sources[#sources + 1] = key
    else
        local name = dest .. ':' .. #tmp
        local keys = {unpack(KEYS, 1, words)}
        keys[#keys + 1] = key
        if redis.call('ZINTERSTORE', name, #keys, unpack(keys)) > 0 then
            sources[#sources + 1] = name
            tmp[#tmp + 1] = name
        end
    end
end

redis.call('DEL', dest)
for start = 1, #sources, CHUNK do
    local keys = {unpack(sources, start, math.min(start + CHUNK - 1, #sources))}
    if start > 1 then keys[#keys + 1] = dest end
    local count = #keys
    keys[#keys + 1] = 'AGGREGATE'
    keys[#keys + 1] = 'MAX'
    redis.call('ZUNIONSTORE', dest, count, unpack(keys))
end
for _, name in ipairs(tmp) do redis.call('DEL', name) end
redis.call('EXPIRE', dest, 10)
return {redis.call('ZCARD', dest), left}
