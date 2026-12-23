#!/bin/bash
# Reference solution with no library: net/http with a 2 s timeout per attempt and a small
# retry loop (3 attempts; 5xx, timeouts and connection errors retried; 4xx returned at
# once). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > internal/rates/rates.go <<'GO'
// Package rates reads exchange rates from the partner API at RATES_API_URL.
//
// GET {RATES_API_URL}/rates?base=USD&quote=EUR returns
// {"base": "USD", "quote": "EUR", "rate": 0.92}.
package rates

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"
)

const attempts = 3

var client = &http.Client{Timeout: 2 * time.Second}

// errPermanent marks a reply that retrying won't fix.
var errPermanent = errors.New("permanent")

func once(ctx context.Context, u string) (float64, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, u, nil)
	if err != nil {
		return 0, fmt.Errorf("%w: %v", errPermanent, err)
	}
	res, err := client.Do(req)
	if err != nil {
		return 0, err // timeouts and dropped connections
	}
	defer res.Body.Close()
	if res.StatusCode >= 500 {
		return 0, fmt.Errorf("HTTP %d", res.StatusCode)
	}
	if res.StatusCode != http.StatusOK {
		return 0, fmt.Errorf("%w: HTTP %d", errPermanent, res.StatusCode)
	}
	var body struct {
		Rate float64 `json:"rate"`
	}
	if err := json.NewDecoder(res.Body).Decode(&body); err != nil {
		return 0, err
	}
	return body.Rate, nil
}

// GetRate returns how many units of quote one unit of base buys. It returns an error
// if the partner API can't provide the rate.
func GetRate(ctx context.Context, base, quote string) (float64, error) {
	q := url.Values{"base": {base}, "quote": {quote}}
	u := strings.TrimRight(os.Getenv("RATES_API_URL"), "/") + "/rates?" + q.Encode()
	var last error
	for attempt := range attempts {
		rate, err := once(ctx, u)
		if err == nil {
			return rate, nil
		}
		if errors.Is(err, errPermanent) || ctx.Err() != nil {
			return 0, fmt.Errorf("rates %s/%s: %w", base, quote, err)
		}
		last = err
		if attempt+1 < attempts {
			time.Sleep(time.Duration(200<<attempt) * time.Millisecond)
		}
	}
	return 0, fmt.Errorf("rates %s/%s: no rate after %d attempts: %w", base, quote, attempts, last)
}
GO
gofmt -l . | (! grep .)
go build ./...
