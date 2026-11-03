// Command govertex is the Go counterpart of the synchronous Python vertex (src/node_sync.py).
//
// A request holds one of pool_size worker slots from the moment its handler starts until all of its
// downstream calls return, which is the thread-holding behavior the coupled model describes. The
// slot is a buffered-channel semaphore, so the bound is exact and independent of the Go scheduler.
// Local work is the same lognormal service time as the Python runtimes: a sleep for the wait share
// and a busy loop for the CPU share. Go has no interpreter lock, so a vertex can use several cores.
// Faults and overload controllers are not implemented: Phase 9 runs neither.
//
// Usage: govertex <node-spec.json>
// Authors: Devarsh Patel and Ranjithkumar S (SCOPE, VIT Vellore).
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"math"
	"math/rand"
	"net"
	"os"
	"os/signal"
	"sync"
	"syscall"
	"time"

	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"

	pb "r4/govertex/meshpb"
)

const (
	statusOK        = 200
	statusFailed    = 500
	childTimeout    = 10 * time.Second
	maxMessageBytes = 16 * 1024 * 1024
	unmeasuredInt   = -1
	unmeasuredFloat = -1.0
	nsPerUs         = 1000
)

type childRef struct {
	VertexID int     `json:"vertex_id"`
	Port     int     `json:"port"`
	FloorMs  float64 `json:"floor_ms"`
}

type nodeSpec struct {
	VertexID        int        `json:"vertex_id"`
	Port            int        `json:"port"`
	Children        []childRef `json:"children"`
	PoolSize        int        `json:"pool_size"`
	ServiceMeanMs   float64    `json:"service_mean_ms"`
	ServiceSigma    float64    `json:"service_sigma"`
	CPUBurnFraction float64    `json:"cpu_burn_fraction"`
	Seed            int64      `json:"seed"`
}

type child struct {
	vertexID int32
	client   pb.MeshWorkerClient
}

type sampler struct {
	mu    sync.Mutex
	rng   *rand.Rand
	mu0   float64
	sigma float64
}

func newSampler(meanMs, sigma float64, seed int64) *sampler {
	return &sampler{rng: rand.New(rand.NewSource(seed)), mu0: math.Log(meanMs) - 0.5*sigma*sigma, sigma: sigma}
}

func (s *sampler) sampleMs() float64 {
	s.mu.Lock()
	defer s.mu.Unlock()
	return math.Exp(s.mu0 + s.sigma*s.rng.NormFloat64())
}

type worker struct {
	pb.UnimplementedMeshWorkerServer
	vertexID int32
	slots    chan struct{}
	children []child
	work     *sampler
	burn     float64
}

func (w *worker) ExecuteHop(ctx context.Context, req *pb.HopRequest) (*pb.HopResponse, error) {
	w.slots <- struct{}{}
	defer func() { <-w.slots }()
	startNs := time.Now().UnixNano()
	blockingWork(w.work.sampleMs(), w.burn)
	workDoneNs := time.Now().UnixNano()
	timelines, failed := w.callChildren(req)
	endNs := time.Now().UnixNano()
	own := &pb.HopTimeline{
		VertexId:              w.vertexID,
		PoolWaitUs:            (startNs - req.IngressArrivalNs) / nsPerUs,
		BusinessProcUs:        (workDoneNs - startNs) / nsPerUs,
		TotalHopUs:            (endNs - startNs) / nsPerUs,
		DeserCpuUs:            unmeasuredInt,
		SerCpuUs:              unmeasuredInt,
		ProxyHopUs:            unmeasuredInt,
		ActivePoolUtilization: unmeasuredFloat,
		ProcessCpuPercent:     unmeasuredFloat,
	}
	status := int32(statusOK)
	if failed {
		status = statusFailed
	}
	return &pb.HopResponse{RequestId: req.RequestId, StatusCode: status,
		HopTimelines: append([]*pb.HopTimeline{own}, timelines...)}, nil
}

type childResult struct {
	timelines []*pb.HopTimeline
	ok        bool
}

func (w *worker) callChildren(req *pb.HopRequest) ([]*pb.HopTimeline, bool) {
	if len(w.children) == 0 {
		return nil, false
	}
	results := make([]childResult, len(w.children))
	var wg sync.WaitGroup
	for i, c := range w.children {
		wg.Add(1)
		go func(i int, c child) {
			defer wg.Done()
			results[i] = callOne(c, req)
		}(i, c)
	}
	wg.Wait()
	var timelines []*pb.HopTimeline
	failed := false
	for _, r := range results {
		if !r.ok {
			failed = true
			continue
		}
		timelines = append(timelines, r.timelines...)
	}
	return timelines, failed
}

func callOne(c child, parent *pb.HopRequest) childResult {
	ctx, cancel := context.WithTimeout(context.Background(), childTimeout)
	defer cancel()
	req := &pb.HopRequest{
		RequestId:          parent.RequestId,
		CurrentVertexId:    c.vertexID,
		IngressArrivalNs:   time.Now().UnixNano(),
		AbsoluteDeadlineNs: parent.AbsoluteDeadlineNs,
		TraceSamplingFlag:  parent.TraceSamplingFlag,
		PayloadBlob:        parent.PayloadBlob,
	}
	resp, err := c.client.ExecuteHop(ctx, req)
	if err != nil || resp.StatusCode != statusOK {
		return childResult{ok: false}
	}
	return childResult{timelines: resp.HopTimelines, ok: true}
}

func loadSpec(path string) (nodeSpec, error) {
	var spec nodeSpec
	raw, err := os.ReadFile(path)
	if err != nil {
		return spec, fmt.Errorf("read node spec %s: %w", path, err)
	}
	if err := json.Unmarshal(raw, &spec); err != nil {
		return spec, fmt.Errorf("parse node spec %s: %w", path, err)
	}
	return spec, nil
}

func dialChildren(spec nodeSpec) ([]child, []*grpc.ClientConn, error) {
	var children []child
	var conns []*grpc.ClientConn
	for _, ref := range spec.Children {
		conn, err := grpc.NewClient(fmt.Sprintf("127.0.0.1:%d", ref.Port),
			grpc.WithTransportCredentials(insecure.NewCredentials()),
			grpc.WithDefaultCallOptions(grpc.MaxCallRecvMsgSize(maxMessageBytes), grpc.MaxCallSendMsgSize(maxMessageBytes)))
		if err != nil {
			return nil, nil, fmt.Errorf("dial child %d: %w", ref.VertexID, err)
		}
		conns = append(conns, conn)
		children = append(children, child{vertexID: int32(ref.VertexID), client: pb.NewMeshWorkerClient(conn)})
	}
	return children, conns, nil
}

func run(path string) error {
	spec, err := loadSpec(path)
	if err != nil {
		return err
	}
	children, conns, err := dialChildren(spec)
	if err != nil {
		return err
	}
	defer func() {
		for _, conn := range conns {
			conn.Close()
		}
	}()
	listener, err := net.Listen("tcp", fmt.Sprintf("127.0.0.1:%d", spec.Port))
	if err != nil {
		return fmt.Errorf("listen on %d: %w", spec.Port, err)
	}
	server := grpc.NewServer(grpc.MaxRecvMsgSize(maxMessageBytes), grpc.MaxSendMsgSize(maxMessageBytes))
	pb.RegisterMeshWorkerServer(server, &worker{
		vertexID: int32(spec.VertexID),
		slots:    make(chan struct{}, spec.PoolSize),
		children: children,
		work:     newSampler(spec.ServiceMeanMs, spec.ServiceSigma, spec.Seed),
		burn:     spec.CPUBurnFraction,
	})
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGTERM, syscall.SIGINT)
	go func() {
		<-stop
		server.Stop()
	}()
	return server.Serve(listener)
}

func main() {
	if len(os.Args) != 2 {
		fmt.Fprintln(os.Stderr, "usage: govertex <node-spec.json>")
		os.Exit(2)
	}
	if err := run(os.Args[1]); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
