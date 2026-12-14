package main

import "net/url"

var urls = []string{
	"https://cdn.wasm.fyi:443/v2/bench/mod_01.wasm?lang=tinygo&tier=fast&q=a%2Bb#sec1",
	"http://api.example.com/users/42/timeline?limit=50&cursor=abc%20def&fmt=json",
	"wss://stream.edge.io:8443/ws/telemetry?region=us-west&v=3&auth=tok_123",
	"https://user:pass@registry.dev/packages/@wasm/core-1.0.tgz?sha=9f8e7d&sig=ok",
}

//export run
func run() int32 {
	var acc uint32 = 2166136261
	for i := 0; i < 600; i++ {
		u, err := url.Parse(urls[i&3])
		if err != nil {
			return -1
		}
		q := u.Query()
		acc = (acc ^ uint32(len(u.Host)) ^ (uint32(len(u.Path)) << 4) ^ uint32(len(q))) * 16777619
	}
	return int32(acc & 0x7fffffff)
}

func main() {}
