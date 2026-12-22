#!/bin/bash
# Reference solution with GORM (AutoMigrate). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get gorm.io/gorm@v1.31.2 gorm.io/driver/postgres@v1.6.3
cat > internal/db/db.go <<'GO'
// Package db reads and writes the workspace's users.
package db

import (
	"context"
	"os"
	"sync"
	"time"

	"gorm.io/driver/postgres"
	"gorm.io/gorm"
)

// User is one workspace member.
type User struct {
	ID        string    `json:"id" gorm:"type:uuid;primaryKey;default:gen_random_uuid()"`
	Name      string    `json:"name" gorm:"not null"`
	Email     string    `json:"email" gorm:"uniqueIndex;not null"`
	CreatedAt time.Time `json:"createdAt"`
}

// NewUser is what CreateUser needs.
type NewUser struct {
	Name  string `json:"name"`
	Email string `json:"email"`
}

var (
	once    sync.Once
	conn    *gorm.DB
	connErr error
)

func open() (*gorm.DB, error) {
	once.Do(func() {
		conn, connErr = gorm.Open(postgres.Open(os.Getenv("DATABASE_URL")), &gorm.Config{})
	})
	return conn, connErr
}

// Migrate creates or updates the database schema. It runs on every deploy, so it must
// be safe to run twice.
func Migrate(ctx context.Context) error {
	d, err := open()
	if err != nil {
		return err
	}
	return d.WithContext(ctx).AutoMigrate(&User{})
}

// GetUsers returns every user in the workspace.
func GetUsers(ctx context.Context) ([]User, error) {
	d, err := open()
	if err != nil {
		return nil, err
	}
	var users []User
	err = d.WithContext(ctx).Order("created_at").Find(&users).Error
	return users, err
}

// CreateUser saves a new user and returns it.
func CreateUser(ctx context.Context, in NewUser) (User, error) {
	d, err := open()
	if err != nil {
		return User{}, err
	}
	u := User{Name: in.Name, Email: in.Email}
	err = d.WithContext(ctx).Create(&u).Error
	return u, err
}
GO
printf 'DATABASE_URL=postgres://user:password@localhost:5432/acme\n' > .env.example
go mod tidy
gofmt -l . | (! grep .)
go build ./...
