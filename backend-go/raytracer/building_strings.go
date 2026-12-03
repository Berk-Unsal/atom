package raytracer

import "strings"

// A pack owns its string table. Bound both cardinality and entry size so a
// dataset with unique or very long metadata cannot grow an unbounded cache.
// Footprint maps remain independent; only immutable string storage is shared.
const (
	maxBuildingStrings     = 4096
	maxBuildingStringBytes = 128
)

type buildingStrings map[string]string

func (pool buildingStrings) intern(value string) string {
	if value == "" || len(value) > maxBuildingStringBytes {
		return value
	}
	if existing, ok := pool[value]; ok {
		return existing
	}
	if len(pool) >= maxBuildingStrings {
		return value
	}
	// Trimmed metadata may otherwise retain a much larger backing string.
	owned := strings.Clone(value)
	pool[owned] = owned
	return owned
}
