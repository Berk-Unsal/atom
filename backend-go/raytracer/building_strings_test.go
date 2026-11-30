package raytracer

import (
	"encoding/json"
	"reflect"
	"strconv"
	"strings"
	"testing"
)

func TestBuildingStringSharingPreservesMetadataAndIndependentMaps(t *testing.T) {
	pool := make(buildingStrings)
	var expected, actual []*BuildingFootprint
	for i := 0; i < maxBuildingStrings+8; i++ {
		f := feature{
			ID: i,
			Properties: map[string]any{
				"NAME": "Çankaya İŞ Merkezi", "building": "YES", "flag": false,
				"height": 12.5, "nullable": nil, "custom": map[string]any{"x": true},
				"weight_reason": "  Original Reason  ", "unique": strconv.Itoa(i),
				"long": strings.Repeat("İ", maxBuildingStringBytes),
			},
			Geometry: geometry{Type: "Polygon", Coordinates: json.RawMessage(`[[[32,39],[33,39],[33,40],[32,39]]]`)},
		}
		expected = appendFeatureFootprints(expected, f, i)
		actual = appendFeatureFootprintsWithStrings(actual, f, i, pool)
	}
	if !reflect.DeepEqual(actual, expected) {
		t.Fatal("string sharing changed footprint metadata or geometry")
	}
	if len(pool) != maxBuildingStrings {
		t.Fatalf("string table size = %d, want bounded capacity %d", len(pool), maxBuildingStrings)
	}
	actual[0].Tags["name"] = "edited"
	if actual[1].Tags["name"] != expected[1].Tags["name"] {
		t.Fatal("one footprint's tag edit changed another footprint")
	}
}

func TestBuildingStringTableBoundsPreserveLongAndNewValues(t *testing.T) {
	pool := make(buildingStrings)
	for i := 0; i < maxBuildingStrings; i++ {
		value := "value-" + strconv.Itoa(i)
		if got := pool.intern(value); got != value {
			t.Fatal("changed value while filling table")
		}
	}
	for _, value := range []string{"", "new value after capacity", strings.Repeat("x", maxBuildingStringBytes+1), "value-0"} {
		if got := pool.intern(value); got != value {
			t.Fatalf("changed value %q at capacity", value)
		}
	}
	if len(pool) != maxBuildingStrings {
		t.Fatal("table grew beyond its entry limit")
	}
	fresh := make(buildingStrings)
	long := strings.Repeat("x", maxBuildingStringBytes+1)
	if fresh.intern(long) != long || len(fresh) != 0 {
		t.Fatal("long metadata changed or entered the bounded table")
	}
}
