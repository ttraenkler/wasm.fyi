package adapter

import "os"

// Windows process exit statistics contain CPU times only. The runner can
// still use peak RSS reported by the adapter itself.
func processStatePeakRSS(*os.ProcessState) int64 { return 0 }
