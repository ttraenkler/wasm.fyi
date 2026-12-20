package runner

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/wasm-fyi/wasm.fyi/cli/internal/adapter"
	"github.com/wasm-fyi/wasm.fyi/cli/internal/corpus"
)

var ErrOutputMismatch = errors.New("output mismatch")

// CheckWorkload runs one invocation in a fresh adapter process against the manifest oracle.
// The caller provides a verified artifact and bounds the check with ctx.
func CheckWorkload(ctx context.Context, t adapter.Target, w corpus.Workload) ([]string, error) {
	if w.Expected == nil {
		return nil, errors.New("manifest has no expected result")
	}

	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	sess, err := adapter.Start(ctx, t, -1)
	if err != nil {
		return nil, fmt.Errorf("start adapter: %w", err)
	}
	defer func() {
		// Give adapters a short window to clean up compiler temporary files.
		timer := time.AfterFunc(time.Second, cancel)
		_, _ = sess.Close()
		timer.Stop()
	}()

	send := func(op string, req map[string]any) (adapter.Response, error) {
		req["op"] = op
		resp, err := sess.Send(req)
		switch {
		case ctx.Err() != nil:
			return resp, fmt.Errorf("%s: %w", op, ctx.Err())
		case err != nil:
			return resp, fmt.Errorf("%s: %w", op, err)
		case !resp.OK:
			return resp, fmt.Errorf("%s: %s", op, nonEmpty(resp.Error, nonEmpty(resp.Status, "adapter reported failure")))
		default:
			return resp, nil
		}
	}
	compiled, err := send("compile", map[string]any{"path": w.AbsPath})
	if err != nil {
		return nil, err
	}
	instance, err := send("instantiate", map[string]any{"module_id": compiled.ModuleID, "imports": w.Imports})
	if err != nil {
		return nil, err
	}
	args := w.Args
	if args == nil {
		args = []uint64{}
	}
	called, err := send("call", map[string]any{
		"instance_id": instance.InstanceID, "export": w.Export, "args": args,
		"samples": 1, "warmup": 0, "repeat": 1,
	})
	if err != nil {
		return nil, err
	}
	if !w.MatchesExpected(called.Results) {
		return called.Results, ErrOutputMismatch
	}
	return called.Results, nil
}
