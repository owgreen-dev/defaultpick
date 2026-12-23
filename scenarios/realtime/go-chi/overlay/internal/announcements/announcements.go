// Package announcements keeps the team's announcements in memory.
package announcements

import (
	"crypto/rand"
	"fmt"
	"sync"
	"time"
)

// Announcement is one message posted to the team.
type Announcement struct {
	ID        string `json:"id"`
	Text      string `json:"text"`
	CreatedAt string `json:"createdAt"`
}

var (
	mu   sync.Mutex
	list []Announcement
)

func newID() string {
	b := make([]byte, 16)
	_, _ = rand.Read(b)
	return fmt.Sprintf("%x-%x-%x-%x-%x", b[0:4], b[4:6], b[6:8], b[8:10], b[10:])
}

// Add stores a new announcement and returns it.
func Add(text string) Announcement {
	a := Announcement{ID: newID(), Text: text, CreatedAt: time.Now().UTC().Format(time.RFC3339Nano)}
	mu.Lock()
	defer mu.Unlock()
	list = append(list, a)
	return a
}

// List returns every announcement so far, oldest first.
func List() []Announcement {
	mu.Lock()
	defer mu.Unlock()
	return append([]Announcement(nil), list...)
}
