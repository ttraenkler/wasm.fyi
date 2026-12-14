package main

import "encoding/json"

type User struct {
	ID        int    `json:"id"`
	Name      string `json:"name"`
	Followers uint32 `json:"followers"`
	Verified  bool   `json:"verified"`
}
type Status struct {
	ID       uint32 `json:"id"`
	Lang     string `json:"lang"`
	Text     string `json:"text"`
	Retweets uint32 `json:"retweets"`
	Likes    uint32 `json:"likes"`
	User     User   `json:"user"`
}
type Timeline struct {
	Statuses []Status `json:"statuses"`
	Count    int      `json:"count"`
}

var payload = []byte("{\"statuses\":[{\"id\":175000000,\"lang\":\"en\",\"text\":\"TinyGo Wasm 1.0 bench #0 #wasm\",\"retweets\":11,\"likes\":23,\"user\":{\"id\":10000,\"name\":\"dev_0\",\"followers\":500,\"verified\":true}},{\"id\":175007919,\"lang\":\"ja\",\"text\":\"TinyGo Wasm 1.0 bench #1 #wasm\",\"retweets\":48,\"likes\":112,\"user\":{\"id\":10013,\"name\":\"dev_1\",\"followers\":697,\"verified\":false}},{\"id\":175015838,\"lang\":\"es\",\"text\":\"TinyGo Wasm 1.0 bench #2 #wasm\",\"retweets\":85,\"likes\":201,\"user\":{\"id\":10026,\"name\":\"dev_2\",\"followers\":894,\"verified\":false}},{\"id\":175023757,\"lang\":\"de\",\"text\":\"TinyGo Wasm 1.0 bench #3 #wasm\",\"retweets\":122,\"likes\":290,\"user\":{\"id\":10039,\"name\":\"dev_3\",\"followers\":1091,\"verified\":false}},{\"id\":175031676,\"lang\":\"en\",\"text\":\"TinyGo Wasm 1.0 bench #4 #wasm\",\"retweets\":159,\"likes\":379,\"user\":{\"id\":10052,\"name\":\"dev_4\",\"followers\":1288,\"verified\":true}},{\"id\":175039595,\"lang\":\"ja\",\"text\":\"TinyGo Wasm 1.0 bench #5 #wasm\",\"retweets\":196,\"likes\":468,\"user\":{\"id\":10065,\"name\":\"dev_5\",\"followers\":1485,\"verified\":false}},{\"id\":175047514,\"lang\":\"es\",\"text\":\"TinyGo Wasm 1.0 bench #6 #wasm\",\"retweets\":233,\"likes\":557,\"user\":{\"id\":10078,\"name\":\"dev_6\",\"followers\":1682,\"verified\":false}},{\"id\":175055433,\"lang\":\"de\",\"text\":\"TinyGo Wasm 1.0 bench #7 #wasm\",\"retweets\":270,\"likes\":646,\"user\":{\"id\":10091,\"name\":\"dev_7\",\"followers\":1879,\"verified\":false}},{\"id\":175063352,\"lang\":\"en\",\"text\":\"TinyGo Wasm 1.0 bench #8 #wasm\",\"retweets\":307,\"likes\":735,\"user\":{\"id\":10104,\"name\":\"dev_8\",\"followers\":2076,\"verified\":true}},{\"id\":175071271,\"lang\":\"ja\",\"text\":\"TinyGo Wasm 1.0 bench #9 #wasm\",\"retweets\":344,\"likes\":824,\"user\":{\"id\":10117,\"name\":\"dev_9\",\"followers\":2273,\"verified\":false}},{\"id\":175079190,\"lang\":\"es\",\"text\":\"TinyGo Wasm 1.0 bench #10 #wasm\",\"retweets\":381,\"likes\":913,\"user\":{\"id\":10130,\"name\":\"dev_10\",\"followers\":2470,\"verified\":false}},{\"id\":175087109,\"lang\":\"de\",\"text\":\"TinyGo Wasm 1.0 bench #11 #wasm\",\"retweets\":418,\"likes\":1002,\"user\":{\"id\":10143,\"name\":\"dev_11\",\"followers\":2667,\"verified\":false}},{\"id\":175095028,\"lang\":\"en\",\"text\":\"TinyGo Wasm 1.0 bench #12 #wasm\",\"retweets\":455,\"likes\":1091,\"user\":{\"id\":10156,\"name\":\"dev_12\",\"followers\":2864,\"verified\":true}},{\"id\":175102947,\"lang\":\"ja\",\"text\":\"TinyGo Wasm 1.0 bench #13 #wasm\",\"retweets\":492,\"likes\":1180,\"user\":{\"id\":10169,\"name\":\"dev_13\",\"followers\":3061,\"verified\":false}},{\"id\":175110866,\"lang\":\"es\",\"text\":\"TinyGo Wasm 1.0 bench #14 #wasm\",\"retweets\":529,\"likes\":1269,\"user\":{\"id\":10182,\"name\":\"dev_14\",\"followers\":3258,\"verified\":false}},{\"id\":175118785,\"lang\":\"de\",\"text\":\"TinyGo Wasm 1.0 bench #15 #wasm\",\"retweets\":566,\"likes\":1358,\"user\":{\"id\":10195,\"name\":\"dev_15\",\"followers\":3455,\"verified\":false}},{\"id\":175126704,\"lang\":\"en\",\"text\":\"TinyGo Wasm 1.0 bench #16 #wasm\",\"retweets\":603,\"likes\":1447,\"user\":{\"id\":10208,\"name\":\"dev_16\",\"followers\":3652,\"verified\":true}},{\"id\":175134623,\"lang\":\"ja\",\"text\":\"TinyGo Wasm 1.0 bench #17 #wasm\",\"retweets\":640,\"likes\":1536,\"user\":{\"id\":10221,\"name\":\"dev_17\",\"followers\":3849,\"verified\":false}},{\"id\":175142542,\"lang\":\"es\",\"text\":\"TinyGo Wasm 1.0 bench #18 #wasm\",\"retweets\":677,\"likes\":1625,\"user\":{\"id\":10234,\"name\":\"dev_18\",\"followers\":4046,\"verified\":false}},{\"id\":175150461,\"lang\":\"de\",\"text\":\"TinyGo Wasm 1.0 bench #19 #wasm\",\"retweets\":714,\"likes\":1714,\"user\":{\"id\":10247,\"name\":\"dev_19\",\"followers\":4243,\"verified\":false}},{\"id\":175158380,\"lang\":\"en\",\"text\":\"TinyGo Wasm 1.0 bench #20 #wasm\",\"retweets\":751,\"likes\":1803,\"user\":{\"id\":10260,\"name\":\"dev_20\",\"followers\":4440,\"verified\":true}},{\"id\":175166299,\"lang\":\"ja\",\"text\":\"TinyGo Wasm 1.0 bench #21 #wasm\",\"retweets\":788,\"likes\":1892,\"user\":{\"id\":10273,\"name\":\"dev_21\",\"followers\":4637,\"verified\":false}},{\"id\":175174218,\"lang\":\"es\",\"text\":\"TinyGo Wasm 1.0 bench #22 #wasm\",\"retweets\":825,\"likes\":1981,\"user\":{\"id\":10286,\"name\":\"dev_22\",\"followers\":4834,\"verified\":false}},{\"id\":175182137,\"lang\":\"de\",\"text\":\"TinyGo Wasm 1.0 bench #23 #wasm\",\"retweets\":862,\"likes\":2070,\"user\":{\"id\":10299,\"name\":\"dev_23\",\"followers\":5031,\"verified\":false}},{\"id\":175190056,\"lang\":\"en\",\"text\":\"TinyGo Wasm 1.0 bench #24 #wasm\",\"retweets\":899,\"likes\":2159,\"user\":{\"id\":10312,\"name\":\"dev_24\",\"followers\":5228,\"verified\":true}},{\"id\":175197975,\"lang\":\"ja\",\"text\":\"TinyGo Wasm 1.0 bench #25 #wasm\",\"retweets\":936,\"likes\":2248,\"user\":{\"id\":10325,\"name\":\"dev_25\",\"followers\":5425,\"verified\":false}},{\"id\":175205894,\"lang\":\"es\",\"text\":\"TinyGo Wasm 1.0 bench #26 #wasm\",\"retweets\":973,\"likes\":2337,\"user\":{\"id\":10338,\"name\":\"dev_26\",\"followers\":5622,\"verified\":false}},{\"id\":175213813,\"lang\":\"de\",\"text\":\"TinyGo Wasm 1.0 bench #27 #wasm\",\"retweets\":1010,\"likes\":2426,\"user\":{\"id\":10351,\"name\":\"dev_27\",\"followers\":5819,\"verified\":false}},{\"id\":175221732,\"lang\":\"en\",\"text\":\"TinyGo Wasm 1.0 bench #28 #wasm\",\"retweets\":1047,\"likes\":2515,\"user\":{\"id\":10364,\"name\":\"dev_28\",\"followers\":6016,\"verified\":true}},{\"id\":175229651,\"lang\":\"ja\",\"text\":\"TinyGo Wasm 1.0 bench #29 #wasm\",\"retweets\":1084,\"likes\":2604,\"user\":{\"id\":10377,\"name\":\"dev_29\",\"followers\":6213,\"verified\":false}},{\"id\":175237570,\"lang\":\"es\",\"text\":\"TinyGo Wasm 1.0 bench #30 #wasm\",\"retweets\":1121,\"likes\":2693,\"user\":{\"id\":10390,\"name\":\"dev_30\",\"followers\":6410,\"verified\":false}},{\"id\":175245489,\"lang\":\"de\",\"text\":\"TinyGo Wasm 1.0 bench #31 #wasm\",\"retweets\":1158,\"likes\":2782,\"user\":{\"id\":10403,\"name\":\"dev_31\",\"followers\":6607,\"verified\":false}},{\"id\":175253408,\"lang\":\"en\",\"text\":\"TinyGo Wasm 1.0 bench #32 #wasm\",\"retweets\":1195,\"likes\":2871,\"user\":{\"id\":10416,\"name\":\"dev_32\",\"followers\":6804,\"verified\":true}},{\"id\":175261327,\"lang\":\"ja\",\"text\":\"TinyGo Wasm 1.0 bench #33 #wasm\",\"retweets\":1232,\"likes\":2960,\"user\":{\"id\":10429,\"name\":\"dev_33\",\"followers\":7001,\"verified\":false}},{\"id\":175269246,\"lang\":\"es\",\"text\":\"TinyGo Wasm 1.0 bench #34 #wasm\",\"retweets\":1269,\"likes\":3049,\"user\":{\"id\":10442,\"name\":\"dev_34\",\"followers\":7198,\"verified\":false}},{\"id\":175277165,\"lang\":\"de\",\"text\":\"TinyGo Wasm 1.0 bench #35 #wasm\",\"retweets\":1306,\"likes\":3138,\"user\":{\"id\":10455,\"name\":\"dev_35\",\"followers\":7395,\"verified\":false}}],\"count\":36}")

//export run
func run() int32 {
	var acc uint32 = 2166136261
	for iter := 0; iter < 3; iter++ {
		var tl Timeline
		if err := json.Unmarshal(payload, &tl); err != nil {
			return -1
		}
		for i := range tl.Statuses {
			st := &tl.Statuses[i]
			v := st.ID + st.Retweets*7 + st.Likes*3 + st.User.Followers + uint32(len(st.Text)+len(st.Lang)+len(st.User.Name))
			if st.User.Verified {
				v += 17
			}
			acc = (acc ^ v) * 16777619
		}
	}
	return int32(acc & 0x7fffffff)
}

func main() {}
