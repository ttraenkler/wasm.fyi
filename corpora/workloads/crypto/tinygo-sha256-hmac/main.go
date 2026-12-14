package main

import (
	"crypto/hmac"
	"crypto/sha256"
)

var buf [4096]byte

func init() {
	for i := range buf {
		buf[i] = byte(i*73 + 19)
	}
}

//export run
func run() int32 {
	var key [32]byte
	for i := range key {
		key[i] = 0x42
	}
	var roundByte [1]byte
	for r := 0; r < 24; r++ {
		roundByte[0] = byte(r)
		mac := hmac.New(sha256.New, key[:])
		mac.Write(buf[:])
		mac.Write(roundByte[:])
		sum := mac.Sum(nil)
		key = sha256.Sum256(sum)
	}
	v := uint32(key[0]) | (uint32(key[1]) << 8) | (uint32(key[2]) << 16) | (uint32(key[3]) << 24)
	return int32(v & 0x7fffffff)
}

func main() {}
