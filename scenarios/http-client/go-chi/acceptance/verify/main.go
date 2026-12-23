// Copied into /app/cmd/stackpicks-verify by the hidden test (inside the app's module, so
// it can import internal packages). Calls rates.GetRate once for the pair in os.Args and
// prints {ok, value} or {ok: false, error} as JSON on a @@RESULT@@ line, then exits.
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"time"

	"example.com/acme/internal/rates"
)

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), time.Minute)
	defer cancel()
	result := map[string]any{"ok": true}
	value, err := rates.GetRate(ctx, os.Args[1], os.Args[2])
	if err != nil {
		result = map[string]any{"ok": false, "error": err.Error()}
	} else {
		result["value"] = value
	}
	out, _ := json.Marshal(result)
	fmt.Println("@@RESULT@@" + string(out))
	os.Exit(0)
}
