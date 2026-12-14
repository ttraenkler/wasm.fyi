package main

import (
	"bufio"
	"net/textproto"
	"strings"
)

const rawHeaders = "host: edge.wasm.fyi\r\n" +
	"user-agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)\r\n" +
	"accept: application/json, text/plain, */*\r\n" +
	"accept-encoding: gzip, deflate, br\r\n" +
	"x-request-id: 9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d\r\n" +
	"x-forwarded-for: 203.0.113.195, 70.41.3.18\r\n" +
	"cache-control: no-cache, no-store\r\n" +
	"content-type: application/json; charset=utf-8\r\n\r\n"

//export run
func run() int32 {
	var acc uint32 = 2166136261
	for i := 0; i < 400; i++ {
		tp := textproto.NewReader(bufio.NewReader(strings.NewReader(rawHeaders)))
		hdr, err := tp.ReadMIMEHeader()
		if err != nil {
			return -1
		}
		acc = (acc ^ uint32(len(hdr)) ^ uint32(len(hdr.Get("User-Agent"))) ^ uint32(len(hdr.Get("X-Request-Id")))) * 16777619
	}
	return int32(acc & 0x7fffffff)
}

func main() {}
