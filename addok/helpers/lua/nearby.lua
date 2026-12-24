-- Best documents of some geohash cells, for each of their precisions.
-- KEYS are, in this order:
-- - the words and the filters: a document must be in all of them
-- - the cells, finest precision first: it must be in one of them
-- - the completions, if any: it must be in one of them
-- Args are:
-- - unique name to be used for tmp key (see zinter.lua)
-- - the number of words and filters
-- - the number of cells
-- - the number of items to retrieve for each precision
local tmp = ARGV[1]
local words, cells = tonumber(ARGV[2]), tonumber(ARGV[3])
local limit = tonumber(ARGV[4])
local ids, taken = {}, {}
local found, scores, positions = {}, {}, {}

local function add(keys)
    if redis.call('ZINTERSTORE', tmp, #keys, unpack(keys)) == 0 then
        return
    end
    -- Wider cells also hold what the finer ones gave.
    local best = redis.call('ZREVRANGE', tmp, 0, limit + #ids - 1, 'WITHSCORES')
    for i = 1, #best, 2 do
        local id, score = best[i], tonumber(best[i + 1])
        if not taken[id] then
            if not scores[id] then
                found[#found + 1] = id
                positions[id] = #found
            end
            scores[id] = math.max(score, scores[id] or 0)
        end
    end
end

local function take_best()
    table.sort(found, function (a, b)
        if scores[a] ~= scores[b] then return scores[a] > scores[b] end
        return positions[a] < positions[b]
    end)
    for i = 1, math.min(limit, #found) do
        ids[#ids + 1] = found[i]
        taken[found[i]] = true
    end
    found, scores, positions = {}, {}, {}
end

for position = words + 1, words + cells do
    local cell = KEYS[position]
    if position > words + 1 and #cell < #KEYS[position - 1] then
        take_best()
    end
    local keys = {unpack(KEYS, 1, words)}
    keys[words + 1] = cell
    if #KEYS == words + cells then
        add(keys)
    end
    for completion = words + cells + 1, #KEYS do
        keys[words + 2] = KEYS[completion]
        add(keys)
    end
end
take_best()
redis.call('DEL', tmp)
return ids
