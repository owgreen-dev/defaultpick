// Copied into /app/cmd/stackpicks-verify by the checker (inside the app's module, so it
// can import internal packages). Calls the entry point once, then exits even if the job
// library left goroutines running.
package main

import (
	"context"
	"fmt"
	"os"
	"time"

	"example.com/acme/internal/jobs"
)

func main() {
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
	defer cancel()
	if err := jobs.SendWeeklyDigest(ctx); err != nil {
		fmt.Fprintln(os.Stderr, "SendWeeklyDigest:", err)
		os.Exit(1)
	}
	os.Exit(0)
}
