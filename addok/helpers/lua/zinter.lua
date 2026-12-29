-- Like a sinter, but on sorted set.
-- Args are:
-- - unique name to be used for tmp key (we don't pass it has key
--   to make the API simpler, and because it's tmp, so no cluster issue)
-- - the number of items to retrieve
-- - optionally, the number of documents above which a set is large
-- - the number of documents below which large sets are intersected anyway
-- - the lowest score of a word in a name of N - 1 words, of N words, of N + 1 words,
--   etc., for N words in KEYS (see name_scores): between the second one and the first
--   one, a name has N words; above the first one, it is too short to hold them all
--
-- Redis needs to loop over the smallest set entirely. When even this one is large
-- ("rue de la loire"), only read the documents where the words matter most: the best
-- ones of the rarest word, then the names that are long enough.
local LARGE = tonumber(ARGV[3]) or math.huge
local HEAD = 500  -- Best documents read.
local READ = 3000  -- Documents read for each number of words,
local ALL = 10000  -- unless there are fewer names than this: then read them all.

local zsets = {}
local smallest, size, word
for i, key in ipairs(KEYS) do
    zsets[i] = redis.call('TYPE', key)['ok'] ~= 'set'
    word = word or zsets[i]
    local count = redis.call(zsets[i] and 'ZCARD' or 'SCARD', key)
    if not size or count < size then
        smallest, size = i, count
    end
    if size < LARGE then break end
end

if size >= LARGE and not word then
    return {}  -- Only filters, that match almost anything.
end

-- Sum, lowest and highest of the scores of a document, or nil if it is not in all the
-- sets.
local function scores(id, first, sum)
    local low, high = sum, sum
    for i, key in ipairs(KEYS) do
        if i ~= first then
            if zsets[i] then
                local score = tonumber(redis.call('ZSCORE', key, id) or '')
                if not score then return nil end
                sum, low, high = sum + score, math.min(low, score), math.max(high, score)
            elseif redis.call('SISMEMBER', key, id) == 0 then
                return nil
            end
        end
    end
    return sum, low, high
end

if size >= LARGE and zsets[smallest] then
    local short, just = tonumber(ARGV[5]), tonumber(ARGV[6])
    -- Without the scores of the names, only the best documents are read: too few.
    local enough = tonumber(just and ARGV[4] or ARGV[2])
    local found, seen = {}, {}
    local exact = false  -- Whether a name made of these N words was read.
    local complete = false  -- Whether all the names of N words were read.
    local function read(first, max, count)
        local ids = redis.call(
            'ZREVRANGEBYSCORE', KEYS[first], max, '-inf', 'WITHSCORES', 'LIMIT', 0, count
        )
        for i = 1, #ids, 2 do
            local id = ids[i]
            if not seen[id] then
                seen[id] = true
                local sum, low, high = scores(id, first, tonumber(ids[i + 1]))
                if sum then
                    found[#found + 1] = {id, sum}
                    exact = exact or (just and low >= just and high < short)
                end
            end
        end
    end
    read(smallest, '+inf', HEAD)
    for j = 5, #ARGV - 1 do
        local first, fewest  -- The word that is in the fewest of these names.
        for i, key in ipairs(KEYS) do
            if zsets[i] then
                local count = redis.call('ZCOUNT', key, ARGV[j + 1], '(' .. ARGV[j])
                if not fewest or count < fewest then first, fewest = i, count end
            end
        end
        read(first, '(' .. ARGV[j], fewest <= ALL and math.max(fewest, READ) or READ)
        if j == 5 then complete = fewest <= ALL end
    end
    if #found >= enough or (complete and exact) then
        table.sort(found, function (a, b)
            if a[2] ~= b[2] then return a[2] > b[2] end
            return a[1] > b[1]
        end)
        local ids = {}
        for i = 1, math.min(tonumber(ARGV[2]), #found) do ids[i] = found[i][1] end
        return ids
    end
end

redis.call('ZINTERSTORE', ARGV[1], #KEYS, unpack(KEYS))
-- `stop` is inclusive, so we do minus one to keep the signature human ready
-- i.e. if I want two elements, I just pass "2", not "1".
local ids = redis.call('ZREVRANGE', ARGV[1], 0, tonumber(ARGV[2]) - 1)
redis.call('DEL', ARGV[1])
return ids
