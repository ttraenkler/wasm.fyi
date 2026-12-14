package main

import "encoding/base64"

var src [16384]byte
var enc [22000]byte
var dec [16384]byte

func init() {
	var s uint32 = 0x9e3779b9
	for i := range src {
		s = s*1664525 + 1013904223
		src[i] = byte(s >> 24)
	}
}

//export run
func run() int32 {
	encObj := base64.RawURLEncoding
	var acc uint32 = 2166136261
	for iter := 0; iter < 16; iter++ {
		encObj.Encode(enc[:], src[:])
		n, err := encObj.Decode(dec[:], enc[:encObj.EncodedLen(len(src))])
		if err != nil {
			return -1
		}
		acc = (acc ^ uint32(n) ^ uint32(dec[0]) ^ uint32(dec[n-1])) * 16777619
	}
	return int32(acc & 0x7fffffff)
}

func main() {}
