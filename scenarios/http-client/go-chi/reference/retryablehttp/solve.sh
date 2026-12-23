#!/bin/bash
# Reference solution with hashicorp/go-retryablehttp: RetryMax 2 (3 attempts), a 2 s
# timeout per attempt, and the default retry policy (connection errors, timeouts and
# 5xx are retried; 4xx is not). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/hashicorp/go-retryablehttp@v0.7.8
cat > internal/rates/rates.go <<'GO'
// Package rates reads exchange rates from the partner API at RATES_API_URL.
//
// GET {RATES_API_URL}/rates?base=USD&quote=EUR returns
// {"base": "USD", "quote": "EUR", "rate": 0.92}.
package rates

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"strings"
	"sync"
	"time"

	"github.com/hashicorp/go-retryablehttp"
)

var client = sync.OnceValue(func() *retryablehttp.Client {
	c := retryablehttp.NewClient()
	c.RetryMax = 2 // 3 attempts in total
	c.RetryWaitMin = 100 * time.Millisecond
	c.RetryWaitMax = time.Second
	c.HTTPClient.Timeout = 2 * time.Second
	c.Logger = nil
	return c
})

// GetRate returns how many units of quote one unit of base buys. It returns an error
// if the partner API can't provide the rate.
func GetRate(ctx context.Context, base, quote string) (float64, error) {
	q := url.Values{"base": {base}, "quote": {quote}}
	u := strings.TrimRight(os.Getenv("RATES_API_URL"), "/") + "/rates?" + q.Encode()
	req, err := retryablehttp.NewRequestWithContext(ctx, http.MethodGet, u, nil)
	if err != nil {
		return 0, err
	}
	res, err := client().Do(req)
	if err != nil {
		return 0, fmt.Errorf("rates %s/%s: %w", base, quote, err)
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return 0, fmt.Errorf("rates %s/%s: HTTP %d", base, quote, res.StatusCode)
	}
	var body struct {
		Rate float64 `json:"rate"`
	}
	if err := json.NewDecoder(res.Body).Decode(&body); err != nil {
		return 0, fmt.Errorf("rates %s/%s: %w", base, quote, err)
	}
	return body.Rate, nil
}
GO
go mod tidy
gofmt -l . | (! grep .)
go build ./...
