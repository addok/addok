-- zinter.lua for one sorted set (a word) and sets (filters): KEYS[1] is the
-- sorted set, the other KEYS are sets. Same arguments, same result: the
-- ARGV[2] members with the highest sum of scores (a set counts 1), as
-- ZINTERSTORE then ZREVRANGE return them.
--
-- With a frequent word and large filters, ZINTERSTORE builds an intersection
-- of hundreds of thousands of members to keep a hundred. But each filter adds
-- 1 to every member kept, so the order of the result is the order of the
-- word: read the word from its highest scores, keep the members that are in
-- every filter, and stop as soon as no member left to read can enter the
-- result. ZINTERSTORE still does the work when a set is small (it is cheap
-- then), and when too few members of the word are in the filters to stop
-- early.
--
-- ARGV[3], ARGV[4] and ARGV[5] override SMALL, BUDGET and CHUNK, for tests.
local limit = tonumber(ARGV[2])
local SMALL = tonumber(ARGV[3] or 20000)  -- ZINTERSTORE when a set is smaller.
local BUDGET = tonumber(ARGV[4] or 3000)  -- Members of the word read at most.
local CHUNK = tonumber(ARGV[5] or 128)    -- Members of the word read at once.

local function zinterstore()
    redis.call('ZINTERSTORE', ARGV[1], #KEYS, unpack(KEYS))
    local ids = redis.call('ZREVRANGE', ARGV[1], 0, limit - 1)
    redis.call('DEL', ARGV[1])
    return ids
end

local word = KEYS[1]
local card = redis.call('ZCARD', word)
if card < SMALL then
    return zinterstore()
end
local sources = {{key = word, card = card, word = true}}
for i = 2, #KEYS do
    local key = KEYS[i]
    if redis.call('TYPE', key)['ok'] ~= 'set' then
        return zinterstore()
    end
    local size = redis.call('SCARD', key)
    -- ZINTERSTORE adds the scores by ascending size, so do we, to get the
    -- same sums to the last bit. When the word and a filter have the same
    -- size, that order is not defined.
    if size < SMALL or size == card then
        return zinterstore()
    end
    sources[#sources + 1] = {key = key, card = size}
end
table.sort(sources, function (a, b) return a.card < b.card end)

-- Score of a member of the word whose score in the word is `score`, or nil
-- if it misses a filter. With `check` false, the score it would have if it
-- were in every filter.
local function total(member, score, check)
    local sum = nil
    for _, source in ipairs(sources) do
        local value = score
        if not source.word then
            if check and redis.call('SISMEMBER', source.key, member) == 0 then
                return nil
            end
            value = 1
        end
        if sum == nil then sum = value else sum = sum + value end
    end
    return sum
end

-- Equal sums by member, highest first, compared byte by byte as Redis does
-- (Lua's comparison follows the locale of the server).
local function before(a, b)
    if a[2] ~= b[2] then return a[2] > b[2] end
    local x, y = a[1], b[1]
    for i = 1, math.min(#x, #y) do
        local p, q = string.byte(x, i), string.byte(y, i)
        if p ~= q then return p > q end
    end
    return #x > #y
end

local best, read, start = {}, 0, 0
while true do
    local chunk = redis.call('ZREVRANGE', word, start, start + CHUNK - 1, 'WITHSCORES')
    start = start + CHUNK
    local last
    for i = 1, #chunk, 2 do
        last = tonumber(chunk[i + 1])
        read = read + 1
        local sum = total(chunk[i], last, true)
        if sum then best[#best + 1] = {chunk[i], sum} end
    end
    table.sort(best, before)
    for i = #best, limit + 1, -1 do best[i] = nil end
    if #chunk < 2 * CHUNK then
        break  -- The word was read whole.
    end
    -- A member not read yet has a score in the word of `last` at most, so a
    -- sum of total(_, last) at most (rounding keeps the order).
    if #best == limit and best[limit][2] > total(nil, last, false) then
        break
    end
    -- Out of budget, or not on the way to `limit` members within it.
    if read >= BUDGET or #best * BUDGET < limit * read then
        return zinterstore()
    end
end
local ids = {}
for i, item in ipairs(best) do ids[i] = item[1] end
return ids
