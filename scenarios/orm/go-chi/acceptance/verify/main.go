// Copied into /app/cmd/stackpicks-verify by the checker (inside the app's module, so it
// can import internal packages). Runs one data-layer call (migrate | create <json> |
// list), prints the result as JSON, then exits even if a connection pool is still open.
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"time"

	"example.com/acme/internal/db"
)

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
	defer cancel()
	var out any
	var err error
	switch os.Args[1] {
	case "migrate":
		err = db.Migrate(ctx)
	case "create":
		var in db.NewUser
		if err = json.Unmarshal([]byte(os.Args[2]), &in); err == nil {
			out, err = db.CreateUser(ctx, in)
		}
	case "list":
		out, err = db.GetUsers(ctx)
	default:
		err = fmt.Errorf("unknown op %s", os.Args[1])
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, os.Args[1]+":", err)
		os.Exit(1)
	}
	b, err := json.Marshal(out)
	if err != nil {
		fmt.Fprintln(os.Stderr, "marshal:", err)
		os.Exit(1)
	}
	fmt.Println("@@RESULT@@" + string(b))
	os.Exit(0)
}
