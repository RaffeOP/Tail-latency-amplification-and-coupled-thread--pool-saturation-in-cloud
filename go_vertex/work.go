package main

import "time"

// Sleep overshoot on the test Mac, fit to Go time.Sleep for 1-12 ms requests: about 0.4 ms + 0.10 t.
// The Python runtimes apply their own fit (src/service_work.py); both aim at the drawn service time,
// and the realized business time is checked from the hop records in every run.
const (
	sleepOvershootBaseMs = 0.4
	sleepOvershootSlope  = 0.10
)

func compensatedSleep(targetMs float64) time.Duration {
	corrected := (targetMs - sleepOvershootBaseMs) / (1.0 + sleepOvershootSlope)
	if corrected < 0 {
		corrected = 0
	}
	return time.Duration(corrected * float64(time.Millisecond))
}

func burnCPU(d time.Duration) {
	deadline := time.Now().Add(d)
	x := 0
	for time.Now().Before(deadline) {
		x++
	}
	_ = x
}

// blockingWork waits for the I/O share of the service time and spins for the CPU share.
func blockingWork(serviceMs, burnFraction float64) {
	burnMs := serviceMs * burnFraction
	time.Sleep(compensatedSleep(serviceMs - burnMs))
	burnCPU(time.Duration(burnMs * float64(time.Millisecond)))
}
