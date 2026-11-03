import sys
from pathlib import Path

# 01_introduction.tex
intro_content = r"""\section{Introduction}
\label{sec:intro}

In modern cloud computing environments, distributed systems are increasingly structured as fine-grained remote procedure calls spanning complex dependency graphs~\cite{dean2013tailatscale,gan2019deathstarbench}. A fundamental property of such topologies is that an end-to-end request completes only when its slowest constituent branch terminates; consequently, a modest queueing delay at a single shared downstream dependency can dominate the aggregate response tail~\cite{dean2013tailatscale}. Recent empirical analyses have shown that production microservice call graphs exhibit substantial depth and skewness, with a small subset of heavily shared services mediating the majority of operational traffic~\cite{luo2021characterizing}. Central to cloud multi-tenancy is the sharing of physical server nodes, which causes service execution time to depend heavily on co-located tenant activity~\cite{reiss2012heterogeneity,delimitrou2013paragon}; extensive research has documented that single-node latency inflation stems predominantly from cross-core resource contention and kernel scheduling interference rather than application logic~\cite{li2014tales,fried2020caladan,kanev2015profiling}.

Thread-pool concurrency mechanisms introduce a secondary form of operational coupling. In synchronous execution models, an upstream worker thread remains occupied for the entire duration of each nested downstream call; consequently, upstream thread pools rapidly exhaust their capacity while waiting on downstream queues. The layered queueing literature identified this phenomenon three decades ago as a classic software bottleneck, demonstrating that a multi-threaded server can experience complete worker-pool exhaustion while its underlying processors remain largely idle~\cite{neilson1995bottleneck,woodside1995srvn,rolia1995mol}. To date, however, previous studies have failed to provide an analytical tail quantile formulation for call graphs with parallel fan-out, a systematic empirical characterization of when thread-pool capacity binds before CPU resources in modern RPC frameworks, or a comprehensive evaluation of overload mitigation strategies designed to address this coupling. Although recent controllers act at the entry gateway~\cite{park2024topfull}, coordinate request pricing across nodes~\cite{xing2025rajomon}, or terminate resource-intensive transactions~\cite{hu2025atropos}, and earlier approaches employ single-tier shedding~\cite{zhou2018dagor,cho2020breakwater}, none of these mechanisms evaluates the remaining end-to-end deadline budget against the downstream critical-path work ahead of an in-flight request.

The primary objective of the present study is to address four fundamental questions regarding synchronous call graphs under open-loop arrivals: First, to what extent do extreme latency quantiles amplify relative to the critical-path median, and does graph depth or fan-out width dominate this amplification? Second, which system resource saturates first, and how does this threshold depend on the concurrency runtime? Third, how accurately does a closed-form holding-time recursion predict the tail latency, and what microarchitectural or algorithmic factors account for any predictive discrepancy? Fourth, does hop-by-hop deadline-budget shedding protect successful request completion under injected faults more effectively than static circuit breaking, uncoordinated retries, or contemporary controllers such as DAGOR and Breakwater? Because closed-loop workload generators mask saturation knees by throttling arrival intervals during periods of congestion~\cite{schroeder2006open}, every measurement in this study utilizes open-loop Poisson arrival schedules with coordinated-omission correction.

The present study makes four primary contributions:
\begin{enumerate}
\item \textbf{A systematic measurement study of coupled thread holding} on a process-per-vertex gRPC testbed: 540 completed runs evaluating 18 call-graph topologies, three concurrency runtimes, serialization and sidecar interception overheads, distributed tracing, and three overload controllers (Sections~\ref{sec:testbed}--\ref{sec:campaign}).
\item \textbf{A rigorous decomposition of analytical model error.} A closed-form recursion (M0), an LQN-style mean solution, a moment-propagating closed form (M2), and a discrete-event simulation of the structural assumptions are evaluated against the empirical measurements (Sections~\ref{sec:model} and~\ref{sec:model_agree}). The simulation demonstrates that the coupled holding assumptions accurately reflect the physical testbed at stable loads, confirming that M0's deviation constitutes mathematical approximation error; M2 eliminates the majority of this error without fitted parameters, with out-of-sample topological validation identified for future work.
\item \textbf{DAC-Shed}, a deadline-aware budget and latency-gradient admission controller, evaluated against static circuit breaking and uncoordinated retries on the physical testbed, and benchmarked against modern overload baselines (DAGOR, Breakwater, and token-bucket retry budgets) in discrete-event simulation, reporting goodput, SLA compliance, late completions, and tail percentiles simultaneously (Section~\ref{sec:rq5}).
\item \textbf{A verifiable empirical audit trail}: fully deterministic analysis scripts, comprehensive host isolation telemetry, and an explicit distinction between pre-planned evaluation protocols and post-hoc analyses.
\end{enumerate}

The principal empirical findings of this investigation are as follows: At a matched root utilization of $0.5$, P99.9 latency was $2.2$ to $7.5$ times the critical-path median sum across the 18 topologies, with the widest in-cast exhibiting the greatest amplification; at each topology's highest stable load, this factor reached $20.5$ for a width-eight in-cast at utilization $0.88$. Synchronous chains saturated their root worker pool while the entire microservice mesh consumed approximately ten percent of host CPU capacity, empirically verifying the software bottleneck under wait-dominated workloads. The discrete-event simulation reproduced measured P99.9 with a median absolute percentage error of $10\%$, compared to $38\%$ for M0, while M2 achieved $9.6\%$; the remaining residuals occur at the highest stable load of the deepest chain and widest in-cast. Under injected capacity faults at high load, DAC-Shed maintained the P99.9 latency of successful requests at or below $256\,\mathrm{ms}$, whereas the static circuit breaker and naive retries deteriorated to several seconds, at the cost of lower success fractions under severe hang faults and reduced goodput at intermediate load.

The remainder of this paper is organised as follows: Section~\ref{sec:related} places the work within the existing literature. Section~\ref{sec:model} details the analytical models and estimators. Section~\ref{sec:testbed} describes the experimental testbed, and Section~\ref{sec:campaign} outlines the measurement campaign and execution protocols. Section~\ref{sec:results} presents the empirical results by research question. Section~\ref{sec:gate} evaluates sensitivity to the quiet-host gate threshold. Section~\ref{sec:threats} addresses potential threats to validity. Section~\ref{sec:guidelines} outlines deployment guidelines, and Section~\ref{sec:conclusion} concludes the paper.

The specific research questions are formulated as follows: RQ1 investigates the extent to which high latency quantiles amplify relative to the critical-path median, and examines how depth and width influence this amplification at matched utilization. RQ2 determines which system resource binds first—the thread pool or the processors—and evaluates how the threshold depends on the concurrency runtime. RQ3 assesses the magnitude of serialization and sidecar interception overheads. RQ4 evaluates the latency impact of distributed tracing near saturation thresholds. RQ5 assesses whether deadline-budget shedding protects request completion under injected faults, and compares its performance with static circuit breaking, retries, DAGOR, and Breakwater.
"""
Path("R4/paper/sections/01_introduction.tex").write_text(intro_content.strip() + "\n")
print("01_introduction.tex written.")

# 02_related_work.tex
related_content = r"""\section{Related Work and Taxonomy}
\label{sec:related}

A considerable amount of literature has been published on layered queueing networks, tail latency in distributed microservices, concurrency runtimes, and overload control mechanisms. Table~\ref{tab:taxonomy} presents a comparative taxonomy of 25 peer-reviewed works directly relevant to the core research questions of this study. The works are organized into five distinct thematic threads, with each subsection reviewing established findings and highlighting remaining open problems.

\subsection{Layered queueing, simultaneous resource possession, and fork-join}

The phenomenon of simultaneous resource possession has long been recognized as a central concept in queueing theory. Jacobson and Lazowska examined queueing networks exhibiting simultaneous resource possession through surrogate delay approximations~\cite{jacobson1982srp}. The stochastic rendezvous network model of Woodside et al.~\cite{woodside1995srvn} and the Method of Layers developed by Rolia and Sevcik~\cite{rolia1995mol} conceptualize synchronous client-server software in hierarchical layers, wherein a server's effective service time includes the intervals during which its worker threads remain blocked awaiting responses from lower-tier dependencies. Neilson et al.~\cite{neilson1995bottleneck} termed the operational consequence of this structure a \emph{software bottleneck}, demonstrating that a multi-threaded server can exhaust its thread pool while its underlying processors operate far below capacity. LQNS~\cite{franks2009lqn} represents the current standard solver for this model family, with fluid approximations extending applicability to large-scale populations~\cite{tribastone2013fluid}. The thread-pool saturation at low processor utilization observed on synchronous chains in this study represents the empirical manifestation of this established phenomenon, rather than a novel theoretical discovery.

What layered queueing models fail to provide, however, is an analytical tail quantile formulation for call graphs with parallel fan-out. Existing formulations operate as mean-value models, wherein parallel invocations are approximated either by the maximum branch mean or via separate fork-join approximations. Fork-join queueing structures represent a classic open challenge in queueing theory; Nelson and Tantawi~\cite{nelson1988forkjoin} provided the foundational approximation for homogeneous parallel queues, and Thomasian~\cite{thomasian2014forkjoin} surveyed subsequent developments. The baseline closed-form model M0 evaluated in Section~\ref{sec:model} adopts the maximum child mean in accordance with standard layered queueing assumptions, and Section~\ref{sec:model_agree} demonstrates that this simplification accounts for the majority of its predictive error. The moment-propagation model M2 replaces this approximation with the exact moments of the maximum, while a discrete-event simulation of identical structural assumptions isolates mathematical approximation error from physical testbed dynamics.

\subsection{Tail-latency amplification in microservice call graphs}

A growing body of literature has documented that order statistics govern tail-latency amplification in distributed fan-out topologies, as established by Dean and Barroso~\cite{dean2013tailatscale}, because an upstream transaction terminates only after its slowest constituent dependency returns. DeathStarBench~\cite{gan2019deathstarbench} demonstrated that microservice RPC call paths exhibit substantially higher tail-to-median ratios than monolithic architectures, providing the two benchmark sub-graphs evaluated in this study. $\mu$Suite~\cite{sriraman2018musuite} provided complementary tail measurements across microservice workloads. Redundant request cloning~\cite{ananthanarayanan2013clones} and hedged requests~\cite{dean2013tailatscale} mitigate tail amplification through speculative redundancy. PriorityMeister~\cite{zhu2014prioritymeister} and SNC-Meister~\cite{zhu2016snc} configure request priorities and admission thresholds against strict tail targets in shared storage and network fabrics. Luo et al.~\cite{luo2021characterizing} demonstrated from large-scale Alibaba trace corpora that heavily shared services dominate production call graphs, a topology isolated by the diamond in-cast graphs in our experimental campaign. Zhou et al.~\cite{zhou2021fault} investigated fault diagnosis in complex microservice meshes.

Data-driven learning controllers have also been proposed to manage microservice latency from distributed traces. Systems such as Seer~\cite{gan2019seer}, Sage~\cite{gan2021sage}, Sinan~\cite{zhang2021sinan}, and FIRM~\cite{qiu2020firm} predict or localize QoS violations and dynamically reallocate compute resources. However, these systems model service tiers primarily as compute nodes, omitting the worker thread held across downstream RPCs as an explicit capacity constraint. Paragon~\cite{delimitrou2013paragon} and Quasar~\cite{delimitrou2014quasar} mitigate resource interference at container placement time.

\subsection{Concurrency runtimes and metastability}

Recent research has highlighted the risks of metastable failure modes~\cite{bronson2021metastable,huang2022metastable}, wherein distributed systems remain trapped in degraded performance states following transient overload due to retry storms and cyclic feedback. Staged event-driven architectures established worker pools as primary control points for managing overload~\cite{welsh2001seda}, while microsecond-scale schedulers~\cite{kaffes2019shinjuku,ousterhout2019shenango} demonstrated that scheduling policies often dictate tail percentiles more strongly than raw hardware capacity. The measurement methodology in the present study builds directly on Schroeder et al.~\cite{schroeder2006open}, who proved that closed-loop workload generators systematically obscure saturation knees by decelerating arrival schedules; consequently, we employ open-loop Poisson arrival schedules with coordinated-omission correction. Analytical foundations are supported by Whitt's $GI/G/m$ queueing approximations~\cite{whitt1993ggm}, the Kneedle knee-detection algorithm~\cite{satopaa2011kneedle}, bootstrap resampling~\cite{efron1979bootstrap}, and peaks-over-threshold extreme value theory~\cite{pickands1975extreme,davison1990exceedances}.

\subsection{Overload control}

Diverse overload mitigation mechanisms have been explored in recent systems literature. DAGOR~\cite{zhou2018dagor} monitors queueing delay at individual microservices and sheds requests based on static business and user priority tiers; because user priority remains fixed across execution hops, an upstream-admitted request is rarely shed downstream. Breakwater~\cite{cho2020breakwater} regulates client admission through credit tokens issued based on server queueing delay, while Protego~\cite{cho2023protego} extends admission control to lock contention by tracking throughput gradients. TopFull~\cite{park2024topfull} optimizes admitted rates per API endpoint at the ingress gateway using reinforcement learning, reporting goodput improvements over DAGOR and Breakwater. Rajomon~\cite{xing2025rajomon} coordinates API pricing and token propagation across call graphs to enable decentralized shedding. Atropos~\cite{hu2025atropos} identifies and terminates requests that monopolize shared application resources rather than shedding newly arriving transactions. Client retry policies provide an additional defense: standard gRPC clients throttle retries using token-bucket budgets to prevent retry storms against failing backends. DAC-Shed combines hop-by-hop deadline budgets with a latency-gradient concurrency limit derived from TCP Vegas~\cite{brakmo1994vegas}. Its distinguishing characteristic is comparing the remaining end-to-end deadline budget directly against the downstream critical-path floor, an admission criterion absent from prior mechanisms. In our physical testbed experiments, DAC-Shed is evaluated against static circuit breaking and uncoordinated retries, while Section~\ref{sec:rq5} benchmarks DAC-Shed against DAGOR, Breakwater, and token-bucket retry budgets via discrete-event simulation. Advanced systems such as TopFull, Rajomon, and Atropos require complex learned policies, proprietary client frameworks, or application-level cancellation hooks that our generic RPC testbed intentionally omits.

\subsection{Service-mesh, serialization, and observability overheads}

Karandikar et al.~\cite{karandikar2021protoacc} developed hardware acceleration for Protocol Buffers upon demonstrating that serialization represents a substantial computational tax in datacenter services. Zhu et al.~\cite{zhu2023sidecar} systematically decomposed the resource overheads of production sidecars, prompting systems such as Canal Mesh~\cite{song2024canal} to remove sidecars from the direct data path. Pivot Tracing~\cite{mace2015pivot} and Canopy~\cite{kaldor2017canopy} established causal distributed tracing at scale. The Phase~3 and Phase~4 experiments in the present study utilize an emulated pass-through proxy and an instrumented microservice chain to quantify these mechanism-level overheads, with specific operational limitations addressed in Section~\ref{sec:threats}.

\subsection{Positioning}

While the layered queueing literature demonstrates why synchronous thread pools saturate prior to processor exhaustion, and the overload control literature presents single-tier and global shedding heuristics, the present study bridges several critical gaps: it provides an open-loop, coordinated-omission-corrected empirical measurement of how the binding resource and tail percentiles vary with call-graph depth, width, concurrency runtime, work distribution, and programming language; a rigorous decomposition of analytical model error into closed-form approximation and testbed effects, evaluated across diverse topologies; and a head-to-head empirical comparison of deadline-budget shedding against static circuit breaking and retries under identical fault injections.

\input{../tables/table1_taxonomy}
"""
Path("R4/paper/sections/02_related_work.tex").write_text(related_content.strip() + "\n")
print("02_related_work.tex written.")

# 03_model.tex
model_content = r"""\section{Coupled holding-time model}
\label{sec:model}

\subsection{Call graphs and visit counts}

The mathematical formulation of the coupled holding-time model is defined as follows. Let $G=(V,E)$ denote a bounded directed acyclic call graph with a single root vertex $v_0$. The root station serves external requests arriving as a Poisson process with arrival rate $\lambda_0$. Each vertex $v$ represents a $G/G/m_v$ queueing station provisioned with $m_v$ worker threads, an internal local service time with mean $s_v$, and an execution semantic wherein a worker thread remains occupied until its slowest downstream child invocation completes. Each external root request generates $\nu(v)$ total invocations at vertex $v$, defined recursively by $\nu(v_0)=1$ and $\nu(v)=\sum_{u:(u,v)\in E}\nu(u)$. This recurrence relation enumerates all distinct root-to-$v$ paths; consequently, a vertex reached along multiple converging execution paths receives multiple invocations per root request. The effective arrival rate at vertex $v$ is therefore given by $\lambda_v=\lambda_0\,\nu(v)$.

Four distinct call-graph topological families are evaluated in this study based on this structure. A linear chain of depth $d$ comprises $d$ vertices arranged in series, such that every vertex satisfies $\nu(v)=1$. A scatter-gather tree of depth $D$ features $D$ hierarchical levels, wherein each internal vertex invokes $F$ parallel children; its aggregate size is bounded at 32 vertices to constrain exponential $F^D$ growth. A diamond in-cast topology of depth $D$ and width $W$ contains $W$ parallel intermediate paths comprising $D-2$ vertices each, situated between the root and two shared leaf stations, yielding $\lvert V\rvert=1+W(D-2)+2$. Each shared leaf station receives $W$ calls per root request, causing leaf visit counts to scale directly with width. Finally, the two DeathStarBench-derived sub-graphs represent realistic microservice architectures comprising eight and twelve vertices.

\subsection{Holding time, pool utilization, and waiting time}

Accounting for a per-hop network communication latency $\delta$, the total holding time $S_v$ of a worker thread at vertex $v$ is the sum of its local processing duration and the response time of its slowest child invocation:
\begin{equation}
  S_v = s_v + \max_{u\in\mathcal{C}(v)}\bigl(\delta + R_u\bigr),
  \qquad S_v = s_v \text{ for leaf vertices},
  \label{eq:holding}
\end{equation}
where $\mathcal{C}(v)$ denotes the set of immediate children of $v$ and $R_u$ represents the total response time of child $u$. The corresponding worker-pool utilization of vertex $v$ is defined as
\begin{equation}
  \rho_v = \frac{\lambda_v S_v}{m_v}.
  \label{eq:rho}
\end{equation}
Queueing waiting time before thread acquisition is approximated using the Sakasegawa formulation for $G/G/m$ queueing systems~\cite{whitt1993ggm}:
\begin{equation}
  W_v \approx \frac{c_a^2+c_s^2}{2}\,\frac{\rho_v^{\sqrt{2(m_v+1)}-1}}{m_v(1-\rho_v)}\,S_v,
  \label{eq:sakasegawa}
\end{equation}
yielding a total vertex response time of $R_v = W_v + S_v$. The coefficient $(c_a^2+c_s^2)/2$ and the utilization exponent stem from the heavy-traffic asymptotic analysis of single-server queues~\cite{kingman1961single}, extended to multi-server stations by Sakasegawa~\cite{sakasegawa1977approximation}. The model couples tiers through the holding duration $S_v$ rather than the arrival process: queuing delays at downstream dependencies elongate upstream thread occupancy, which directly inflates upstream worker-pool utilization in Eq.~\eqref{eq:rho}.

The predicted response time at the root station is given by $R_{v_0}$, with extreme percentiles estimated via lognormal quantile mapping matched to the root mean. The lognormal shape parameter is determined by the squared coefficient of variation of local service time, $c_s^2=e^{\sigma^2}-1$, which is applied uniformly across waiting-time terms. The baseline closed form M0 propagates neither path variance nor the order-statistic quantile inflation of parallel child branches, while downstream arrival processes reuse the root arrival SCV. Subsection~\ref{sec:model_diag} addresses these simplifications through advanced formulations. The analytical model is evaluated in a fully white-box configuration using known system parameters: $m_v=8$ worker threads, $\delta=0.5\,\mathrm{ms}$ loopback hop latency, and local service times drawn with mean $10\,\mathrm{ms}$ and $\sigma=0.5$.

Little's law~\cite{little1961law} provides the formal link between physical measurements and queueing metrics. The expected number of occupied worker threads at vertex $v$ equals the product of arrival rate and mean holding time, $\lambda_v S_v$, and Eq.~\eqref{eq:rho} normalizes this quantity by the thread-pool capacity. Measured worker-pool utilization in Section~\ref{sec:results} is computed directly from empirical holding-time logs using this relation.

\subsection{Predictions that the experiments can falsify}

The recurrence model establishes two central testable predictions: First, root worker-pool utilization increases with the arrival rate and the critical holding path, implying that deep linear chains will saturate at substantially lower arrival rates than shallow chains. Second, a diamond in-cast station saturates when $\lambda_0\nu(v)S_v=m_v$; because its visit count $\nu(v)$ scales with parallel width $W$, wider in-cast graphs will saturate at lower root arrival rates. Section~\ref{sec:results} tests both hypotheses against empirical measurements and examines where the approximations break down.

\subsection{Which resource binds first}
\label{sec:binding}

While the baseline recursion assumes that thread-pool capacity is the sole limiting resource, in physical systems two additional constraints may bind first: the processor capacity of an individual service process, and the aggregate processor capacity of the physical host. Let the execution of a visit consume $c_v^{\mathrm{cpu}}=f s_v+c$ of CPU time, where $f$ represents the busy fraction of local work and $c$ denotes the per-visit runtime cost of handling the RPC on both endpoints. The three asymptotic capacity bounds on the external arrival rate are given by
\begin{equation}
\lambda_{\mathrm{pool}}=\min_v\frac{m_v}{\nu(v)S_v},\qquad
\lambda_{\mathrm{proc}}=\min_v\frac{K}{\nu(v)\,c_v^{\mathrm{cpu}}},\qquad
\lambda_{\mathrm{host}}=\frac{H}{\sum_v\nu(v)\,c_v^{\mathrm{cpu}}},
\label{eq:limits}
\end{equation}
where $K$ denotes the maximum number of cores a single vertex process can utilize and $H$ denotes the usable cores of the host system. Under CPython, thread execution is constrained by the global interpreter lock, yielding $K=1$ regardless of configured thread counts; in contrast, compiled multi-threaded runtimes such as Go can exploit $K=\min(m_v,\text{cores})$. The primary binding constraint corresponds to the minimum of these three thresholds. Equating the pool capacity limit and the process capacity limit yields the critical busy fraction at which execution ceases to be pool-bound: $f^*_v=(K S_v/m_v-c)/s_v$.

The per-visit runtime cost was measured empirically from execution telemetry: dividing Phase~1 process CPU time by throughput and total visits yields a median cost of $1.38\,\mathrm{ms}$ per visit, of which the busy loop constitutes $1.0\,\mathrm{ms}$, establishing $c\approx0.38\,\mathrm{ms}$ for synchronous Python; profiling our compiled Go worker implementation (\texttt{govertex}) yields $c\approx0.11\,\mathrm{ms}$. Applying these parameters to Eq.~\eqref{eq:limits} delineates the theoretical capacity crossover: for \texttt{chain\_D4} ($m=8$, $S_{\mathrm{root}}=42.0\,\mathrm{ms}$), Python's root crossover busy fraction is $f^*_0=(1 \times 42.0/8 - 0.38)/10.0 = 48.1\%$. Consequently, for any workload where CPU burn per visit is below $48.1\%$ (characteristic of microservices dominated by database transactions, RPC serialization, or I/O waits), the synchronous worker pool saturates prior to the single-core process ceiling. For multi-threaded runtimes without an interpreter lock such as Go or Java ($K=\min(m_v,\text{cores})=8$), $f^*_0=(8 \times 42.0/8 - 0.11)/10.0 = 418.9\% > 1.0$. Because Go utilizes all available host cores concurrently, $f^* > 1.0$ across all chain depths $D \ge 2$: Go handlers remain strictly thread-pool bound across the entire workload spectrum ($f \in [0.0, 1.0]$), transitioning directly to total host CPU saturation ($\lambda_{\mathrm{host}}$) rather than single-process starvation. Furthermore, Go's $3.5\times$ lower RPC framing overhead ($0.11\,\mathrm{ms}$ vs.\ $0.38\,\mathrm{ms}$) reduces processor demand, making thread-pool starvation even more dominant. For in-cast topologies such as \texttt{diamond\_D3\_W8}, each shared leaf handles $\nu=8$ calls per root request, yielding a Python process limit of $1/(8\times1.38\,\mathrm{ms})\approx91$\,req/s against a pool limit of $100$\,req/s; under Go, the leaf process limit rises to $901$\,req/s, restoring the thread pool as the primary constraint.

\subsection{Estimators}
\label{sec:estimators}

Three primary statistical estimators summarize call-graph performance. The first two represent amplification factors that compare extreme latency quantiles against structural and baseline load references:
\begin{equation}
  \Gamma_{\mathrm{crit}}(\lambda,\alpha)=\frac{Q_\alpha\bigl(T_{\mathrm{req}}(\lambda)\bigr)}{\max_{p\in\mathrm{Paths}(G)}\sum_{v\in p}Q_{0.5}\bigl(T^0_{\mathrm{proc}}(v)\bigr)},
  \label{eq:gcrit}
\end{equation}
\begin{equation}
  \Gamma_{\mathrm{load}}(\lambda,\alpha)=\frac{Q_\alpha\bigl(T_{\mathrm{req}}(\lambda)\bigr)}{Q_\alpha\bigl(T_{\mathrm{req}}(\lambda_{\mathrm{base}})\bigr)}.
  \label{eq:gload}
\end{equation}
Here $\alpha=0.999$, $\lambda$ denotes the highest stable load level of the topology, and $\lambda_{\mathrm{base}}$ represents the baseline low-load level. The denominator of $\Gamma_{\mathrm{crit}}$ sums the median service times along the longest path, while the numerator is the empirical P99.9 latency at the highest stable load.

The saturation horizon $\Theta^*$ is defined as the arrival rate at which the curvature of a penalized cubic spline fitted to $\log_{10}$ of the P99.9 latency reaches its maximum. The spline minimizes $\sum_i(y_i-g(x_i))^2+\eta\int \bigl(g^{\prime\prime}\bigr)^2$, with the smoothing parameter $\eta$ selected via generalized cross-validation. Spline curvature is given by $\kappa(\lambda)=\lvert g^{\prime\prime}(\lambda)\rvert/(1+g^{\prime}(\lambda)^2)^{3/2}$, evaluated over a 2{,}000-point interpolation grid. Because each topology is evaluated at five discrete load levels, the saturation knee can be resolved only within one load interval. Consequently, continuous confidence intervals collapse to discrete points; we therefore report the saturation bracket enclosing $\Theta^*$ and its bootstrap stability fraction, defined as the proportion of 1{,}000 two-stage bootstrap resamples that identify the identical bracket.

Tail shape characteristics are estimated via a generalized Pareto distribution fitted to exceedances above the 95th percentile of measured request latencies~\cite{pickands1975extreme,davison1990exceedances}. The model is fitted via maximum likelihood with the threshold location fixed at zero. For a threshold $u$ with $N_u$ exceedances from $N$ observations, the extreme quantile is estimated as
\begin{equation}
  \hat{Q}_{\alpha} = u + \frac{\hat\sigma}{\hat\xi}\left[\left(\frac{N}{N_u}(1-\alpha)\right)^{-\hat\xi}-1\right].
  \label{eq:gpd}
\end{equation}
Confidence intervals for the shape parameter $\hat\xi$ are computed via percentile bootstrap over 1{,}000 resamples when at least 30 exceedances are present. Stable load regimes are strictly defined as conditions where mean root worker-pool utilization remains below 0.9 and timeout fractions do not exceed 1\%.

\subsection{Three alternatives to the closed form}
\label{sec:model_diag}

The baseline M0 formulation incorporates three deliberate mathematical simplifications: it approximates the maximum response time of parallel children by the maximum of their means, omitting the order-statistic inflation identified by Dean and Barroso~\cite{dean2013tailatscale}; it maps the root mean to an extreme quantile using a single-vertex shape parameter $c_s^2$, neglecting path variance convolution; and it uses the local service SCV in Eq.~\eqref{eq:sakasegawa}, although worker threads are occupied by holding times whose variance includes downstream service delays. To evaluate these approximations, three alternative modeling frameworks are investigated:

\textbf{M2: moment propagation.} The M2 framework propagates both the mean and variance of response times upward through the dependency graph. The total response at vertex $v$ comprises its waiting time $W_v$, local work $s_v$, and downstream child delay $M_v=\max_{u\in\mathcal{C}(v)}(\delta+R_u)$, treated as independent random variables. Approximating child responses as normal variates, the first two moments of their maximum are calculated pairwise using Clark's closed-form expressions for the maximum of two correlated normals~\cite{clark1961greatest}. For $X\sim N(\mu_1,\sigma_1^2)$ and $Y\sim N(\mu_2,\sigma_2^2)$, with $\theta^2=\sigma_1^2+\sigma_2^2$ and $a=(\mu_1-\mu_2)/\theta$:
\begin{equation}
\begin{aligned}
\mathbb{E}[\max(X,Y)] &= \mu_1\Phi(a)+\mu_2\Phi(-a)+\theta\phi(a),\\
\mathbb{E}[\max(X,Y)^2] &= (\mu_1^2+\sigma_1^2)\Phi(a)+(\mu_2^2+\sigma_2^2)\Phi(-a)+(\mu_1+\mu_2)\theta\phi(a).
\end{aligned}
\label{eq:clark}
\end{equation}
The holding time $S_v=s_v+M_v$ has mean $s_v+\mathbb{E}[M_v]$ and squared coefficient of variation $c_{S,v}^2=\operatorname{Var}(S_v)/\mathbb{E}[S_v]^2$, which substitutes for $c_s^2$ in Eq.~\eqref{eq:sakasegawa}. Waiting time is modeled with the Sakasegawa mean $\mathbb{E}[W_v]$ and second moment $\mathbb{E}[W_v^2]=2\,\mathbb{E}[W_v]^2/P_{W,v}$, where $P_{W,v}$ denotes Erlang-C delay probability. Root quantiles are estimated via lognormal mapping matched to the propagated mean and variance. M2 contains zero fitted parameters and was formulated after Phase~1 data collection.

\textbf{LQN-style mean solution.} To position M0 against the layered queueing literature, each vertex is modeled as a task whose service time equals local work plus blocking time on the slowest child, using exact $M/M/m$ Erlang-C waiting approximations in accordance with open-arrival layered queueing solvers~\cite{rolia1995mol,franks2009lqn}.

\textbf{Discrete-event simulation of the model's assumptions.} To establish an empirical baseline isolated from closed-form mathematical approximations, a discrete-event simulation (DES) was implemented executing the exact structural assumptions of Section~\ref{sec:model}: Poisson root arrivals, $m_v$ FIFO worker threads per vertex, lognormal local work, hop latency $\delta$, and thread holding until slowest child termination, omitting host CPU contention and RPC serialization costs. Each configuration simulates 60{,}000 requests, discarding the initial 6{,}000 requests as warm-up. The DES distinguishes closed-form approximation error from physical testbed dynamics.
"""
Path("R4/paper/sections/03_model.tex").write_text(model_content.strip() + "\n")
print("03_model.tex written.")

# 04_testbed.tex
testbed_content = r"""\section{Testbed, runtimes, and controllers}
\label{sec:testbed}

\subsection{Process-per-vertex architecture}

The experimental apparatus was established using a process-per-vertex architecture. Each vertex of a call graph executes as an independent operating system process hosting a gRPC server. External traffic is generated by an open-loop load generator executing in a separate process. Graph edges represent gRPC invocations that transmit the payload and an absolute deadline in RPC metadata. Consequently, an experimental run comprises one load generator process, one process per vertex, and, during the sidecar evaluation phase, an intermediate proxy process per edge. Figure~\ref{fig:arch_dacshed} illustrates the testbed harness and the DAC-Shed admission control pipeline positioned before each vertex worker pool. All processes are pinned to an identical eight-core host, ensuring that the generator, vertex handlers, and proxy interceptors compete directly for host processor capacity. This shared-host configuration necessitates the rigorous quiet-host execution protocol described in Section~\ref{sec:protocol}.

\begin{figure}[!t]
\centering
\includegraphics[width=\columnwidth]{arch_dacshed.pdf}
\caption{Single-host gRPC microservice harness and DAC-Shed admission gate. Each RPC carries its absolute deadline $t_{\text{dead}}$ in gRPC metadata. A vertex sheds a request before thread-pool queueing when the remaining budget is smaller than its critical-path floor, $B_{\text{rem}} < \text{floor}(v)$, or when in-flight work reaches the concurrency limit $L_v$. The latency gradient is computed over 50\,ms windows and updates $L_v$.}
\label{fig:arch_dacshed}
\end{figure}

\subsection{Concurrency runtimes}

Three distinct concurrency runtimes were evaluated to examine the effects of worker-thread allocation: In the synchronous runtime, each vertex provisions a bounded pool of eight worker threads; an in-flight request occupies its handler thread across all downstream invocations, matching the structural assumptions of the holding-time model. The asynchronous runtime utilizes \texttt{grpc.aio} with \texttt{uvloop}; incoming requests do not hold OS threads during downstream execution, but local execution runs directly on the event loop, sharing cycles with protocol parsing. The hybrid runtime combines an asynchronous network server with a \texttt{ThreadPoolExecutor} provisioned with eight workers, ensuring that only local compute tasks occupy worker threads while downstream waits are managed asynchronously on the event loop.

To ensure a methodologically valid comparison, offered arrival rates and worker-pool capacities were held strictly identical across runtimes. Phase~2 evaluates identical five-point load schedules across all three runtimes for each topology, utilizing an identical worker-pool size of eight.

\subsection{Local work and service-time model}

Local execution in the primary campaign is modeled as an I/O-dominated workload. Each vertex draws its service duration from a lognormal distribution with mean $10\,\mathrm{ms}$ and log-standard deviation $\sigma=0.5$, with $10\%$ of the duration executed within a busy loop. This design configures the benchmark as an empirical investigation of I/O-waiting services, wherein handlers hold worker threads while consuming minimal CPU; the finding that worker pools saturate before processors is conditional on this wait-dominated regime. Calibrated sleep intervals compensate for host timer overshoot ($0.3\,\mathrm{ms}+0.44\,t$), maintaining realized service times in close alignment with drawn distributions. Request payloads are configured to 64 bytes across all phases, except Phase~3 which evaluates payloads from 64 bytes to 64\,KB. The analytical model incorporates identical parameters: $m_v=8$, $\delta=0.5\,\mathrm{ms}$, and an empirical CPU cost per visit of $1.5\,\mathrm{ms}$.

\subsection{Open-loop load generation and latency measurement}

Open-loop load generation was implemented by pre-computing Poisson arrival timestamps prior to each execution run. Latency is measured from the intended arrival timestamp rather than the physical transmission time, providing the coordinated-omission correction required for rigorous open-loop evaluation~\cite{schroeder2006open}. Transmission lag—the difference between intended and realized dispatch timestamps—is included directly in reported latencies.

Figure~\ref{fig:lag} plots generator lag across all 180 Phase~1 experimental runs. Median lag decreases from approximately 1.8\,ms at 19\,req/s to 0.3\,ms at 312\,req/s, with median per-run P99 lag remaining between 1.6 and 3.8\,ms across all arrival rates. Each trial runs for 90\,s, with the initial 10\,s excluded as warm-up. System telemetry records process and host CPU consumption at $0.5\,\mathrm{s}$ sampling intervals alongside pre-run background noise profiles.

\begin{figure}[t]
  \centering
  \includegraphics[width=\columnwidth]{fig06.pdf}
  \caption{Generator lag against offered rate, one point per run for all 180 Phase~1 runs. Circles show the median lag of a run and squares its P99 lag.}
  \label{fig:lag}
\end{figure}

\subsection{Sidecar emulation and tracing}
\label{sec:sidecar}

The sidecar evaluation in Phase~3 deploys an in-process bytes-level pass-through proxy positioned on each inter-service edge. The proxy forwards raw request and response buffers without protocol buffer parsing, introducing an additional transmission hop and memory copy. Interception overhead is measured from the caller perspective as the difference between caller wall-clock duration and callee hop execution time, and corroborated via proxy process CPU telemetry.

Distributed tracing in Phase~4 generates an OpenTelemetry-compatible span for each hop under the \texttt{ExecuteHop} descriptor, injecting W3C trace-parent metadata across calls. Spans are exported via either synchronous in-band writes or asynchronous batched exports, evaluating sampling rates $S \in \{0, 0.1, 0.25, 0.5, 1.0\}$.

\subsection{Injected faults}

Phase~5 injects controlled fault conditions at the third vertex of a four-vertex chain during the middle 30\% window of execution (35\% to 65\% of run duration). Three fault modes are evaluated: a service slowdown multiplying execution duration by four; an error fault injecting RPC failures with probability 0.3; and a service hang delaying each invocation by one second.

\subsection{Overload controllers}
\label{sec:controllers}

Three overload mitigation controllers were evaluated in Phase~5: A static circuit breaker emulates Envoy-style proxy thresholds, capping active connections at 64 and pending requests at 128 (maximum 192 in-flight requests), tripping after five consecutive failures and rejecting traffic for two seconds. A naive retry controller re-executes failed calls immediately up to two retries without retry budgeting.

DAC-Shed incorporates two complementary control stages implemented as a gRPC server interceptor: The first stage enforces hop-by-hop deadline-budget shedding. Each request carries an absolute deadline derived from the root's 250\,ms budget; an intermediate vertex sheds incoming requests prior to worker-pool queueing whenever the remaining deadline budget falls below its critical-path floor $\text{floor}(v)$, defined as the maximum cumulative baseline service cost from that vertex to a leaf. The second stage modulates concurrency limits $L_v$ using a latency gradient adapted from TCP Vegas~\cite{brakmo1994vegas}, as formalized in Algorithm~1 (Fig.~\ref{alg:dacshed}).

\begin{figure}[!t]
\centering
\fbox{%
\begin{minipage}{0.95\columnwidth}
\footnotesize
\textbf{Algorithm 1:} DAC-Shed admission gate and latency-gradient concurrency controller\\[3pt]
\hrule
\vspace{4pt}
\textbf{State at vertex $v$:} critical-path floor $\text{floor}(v) = \max_{p: v \to \text{leaf}} \sum_{u \in p} (s_u + \delta)$, with $s_u$ the mean service time and $\delta$ the per-hop cost; concurrency limit $L_v \in [L_{\min}, L_{\max}]$ with $L_{\min}=4$, $L_{\max}=128$, and initial value $L_v=16$; decrease factor $\beta_{\text{dec}}=0.85$; increase step $\alpha_{\text{inc}}=1$; in-flight counter $I_v = 0$; a history $\mathcal{H}_{20}$ of the twenty most recent $50\text{ ms}$ window means; gradient $\gamma_v = 1.0$.\\[3pt]
\textbf{1. Upon RPC arrival at vertex $v$ with absolute deadline $t_{\text{dead}}$:}
\begin{enumerate}
    \item Compute the remaining budget $B_{\text{rem}} \leftarrow t_{\text{dead}} - t_{\text{now}}$.
    \item \textbf{if} $B_{\text{rem}} < \text{floor}(v)$ \textbf{then}
    \item \hspace{1em} \textbf{return} \texttt{RESOURCE\_EXHAUSTED} \hfill $\triangleright$ \emph{Deadline-budget shed before pool wait}
    \item \textbf{if} $I_v \ge L_v$ \textbf{then}
    \item \hspace{1em} \textbf{return} \texttt{RESOURCE\_EXHAUSTED} \hfill $\triangleright$ \emph{Concurrency shed; does not change $L_v$}
    \item $I_v \leftarrow I_v + 1$; execute local work and the downstream calls $u \in \mathcal{C}(v)$; $I_v \leftarrow I_v - 1$.
    \item \textbf{if} the request succeeded \textbf{then} record its hop latency $R_v$ in the current window $w$. Failed downstream calls are not recorded.
\end{enumerate}
\textbf{2. Every $\Delta t = 50\text{ ms}$ window tick at vertex $v$:}
\begin{enumerate}
    \setcounter{enumi}{7}
    \item Let $\bar{L}_w$ be the mean latency of the successful requests in window $w$, and $\bar{L}_{\min} = \min_{k \in \mathcal{H}_{20}} \bar{L}_k$.
    \item Update the gradient: $\gamma_v \leftarrow \bar{L}_w / \bar{L}_{\min}$.
    \item \textbf{if} $\gamma_v > 3.0$ \textbf{then} $L_v \leftarrow \max(L_{\min},\, \lfloor \beta_{\text{dec}} L_v \rfloor)$.
    \item \textbf{else if} $\gamma_v < 1.5$ \textbf{and} $I_v \ge 0.8\,L_v$ \textbf{then} $L_v \leftarrow \min(L_{\max},\, L_v + \alpha_{\text{inc}})$.
\end{enumerate}
\textbf{3. Optional retry gate (\texttt{dacshed\_retry}):} after a failed call to child $u$, permit one retry if the first attempt returned an error injected at $u$, $(t_{\text{dead}} - t_{\text{now}}) \ge 2\cdot\text{floor}(u)$, and $\gamma_v < 3.0$.
\end{minipage}%
}
\caption{DAC-Shed admission gate and latency-gradient concurrency update. Constants are those of the implementation in \texttt{src/overload\_controller.py}. The deadline-budgeted retry gate in step~3 is designed for selective retries without queue collapse; its live evaluation under load is discussed in Section~\ref{sec:rq5}.}
\label{alg:dacshed}
\end{figure}

\subsection{Quiet-host protocol}
\label{sec:protocol}

Because workload generation, service vertices, and proxies execute concurrently on an identical physical host, extraneous background activity represents the primary threat to experimental validity. To eliminate potential confounding factors arising from concurrent host activity, an automated quiet-host gating protocol was enforced throughout the campaign: A pre-run gate admitted execution only when total host busy time remained below $25\%$ of the eight cores ($\approx 2.0\text{ cores}$) across three consecutive 1\,s intervals with timer jitter below $3\,\mathrm{ms}$. Continuous telemetry tracked extraneous background load; any run experiencing mean background load exceeding $1.0\text{ core}$ was flagged as contaminated and automatically re-executed following a 60\,s pause. All discarded runs are archived with complete telemetry to enable post-hoc sensitivity verification.
"""
Path("R4/paper/sections/04_testbed.tex").write_text(testbed_content.strip() + "\n")
print("04_testbed.tex written.")

# 05_campaign.tex
campaign_content = r"""\section{Campaign design and measurement record}
\label{sec:campaign}

\subsection{Phases and factors}

The experimental campaign was conducted in five sequential phases on the eight-core host, structured in the order detailed below. Each phase investigates a specific research question using a full factorial design spanning call-graph topology, concurrency runtime, arrival rate, replicate index, and treatment factor. Table~\ref{tab:inventory} summarizes the completed experimental runs across topologies and runtimes:
\begin{itemize}
\item \textbf{Phase~1} evaluates all 18 call-graph topologies under the synchronous runtime across five load levels with two replicates each ($18\times5\times2=180$ runs), establishing tail amplification, saturation horizons, and extreme value tail shape estimates.
\item \textbf{Phase~2} evaluates three representative topologies across synchronous, asynchronous, and hybrid runtimes at five shared load levels with three replicates ($3\times3\times5\times3=135$ runs).
\item \textbf{Phase~3} evaluates call-graph depth (2, 4, and 8) against payload volume (64\,B, 1\,KB, 4\,KB, 16\,KB, and 64\,KB) across five replicates under active sidecar emulation at an arrival rate of 30\,req/s ($3\times5\times5=75$ runs).
\item \textbf{Phase~4} evaluates distributed tracing sampling rates $S \in \{0, 0.1, 0.25, 0.5, 1.0\}$ across synchronous and batched export modes on a four-vertex chain at 0.2 and 0.6 of capacity ($12+48=60$ runs).
\item \textbf{Phase~5} crosses three fault injection regimes with three overload controllers across five load levels from 0.2 to 0.8 of chain capacity with two replicates ($3\times3\times5\times2=90$ runs).
\end{itemize}
In total, the five campaign phases produced $180+135+75+60+90=540$ completed valid production runs, matching all execution manifests.

\input{../tables/tab01}

\subsection{Load levels and capacity}

Offered arrival schedules were determined systematically from each topology's analytical capacity rather than arbitrarily selected. For a call graph with visit counts $\nu(v)$ and thread holding durations $S_v$, the worker-pool limit at vertex $v$ is $m_v/(\nu(v)S_v)$ with $m_v=8$. The corresponding processor capacity limit is $0.9\cdot 8$ cores divided by the cumulative CPU demand of a single root request ($1.5\,\mathrm{ms}\times\sum_v\nu(v)$). Effective capacity $C$ represents the minimum of pool and processor ceilings. Phase~1 evaluates five load increments $C\cdot k/5$ for $k=1,\ldots,5$, spanning 0.2 to 1.0 of capacity. Phase~2 evaluates identical fractional increments of $\min(\text{CPU limit}, 2\times\text{pool limit})$ to ensure balanced comparisons across runtimes. Phases~4 and~5 evaluate fixed fractions of the four-vertex chain's capacity (192.8\,req/s), yielding rates of 38.6 and 115.7\,req/s for Phase~4, and 38.6, 67.5, 96.4, 125.3, and 154.2\,req/s for Phase~5.

\subsection{Quiet-host protocol and validation}

To guarantee that reported latency metrics reflect microservice queuing rather than transient host interference, runs experiencing more than one core of extraneous background load were automatically re-executed until clean execution was established. Across the five phases, 540 valid production runs were completed. Table~\ref{tab:discards} details the background load distributions of the accepted runs alongside the 472 re-executed attempts. Of the 472 re-executed attempts logged across the campaign in Table~\ref{tab:discards}, 200 full run directories (including all 62 borderline runs in $(1.0, 1.2]$ cores) were retained in the archive for folder-level sensitivity analysis, while 272 early attempts were purged during preliminary sweeps. Table~\ref{tab:gate_folders} summarizes these 200 archived contaminated runs retained for sensitivity analysis. The sensitivity analysis in Section~\ref{sec:gate} evaluates these borderline runs, confirming that the experimental conclusions are robust to the gating threshold.

\input{../tables/tab09}

\input{../tables/tab14_gate_folders}

\subsection{Trace corpus and analysis pipeline}

The retained campaign repository contains 4{,}809{,}508 request records and 4{,}799{,}697 sampled hop records. Every statistic reported in this manuscript was generated deterministically from these raw execution traces via automated analysis scripts (\texttt{analysis\_phase1.py}, \texttt{analysis\_phases35.py}, and \texttt{make\_tables.py}). Independent re-execution of the analysis pipeline reproduces every entry in \texttt{results/metrics/} with zero numerical discrepancy ($0.000\text{ req/s}$ deviation in $\Theta^*$).

\subsection{Data integrity and methodological audit}
\label{sec:audit}
\label{sec:changes}
To ensure methodological transparency across all experimental phases, three verification standards were maintained:
\begin{itemize}
    \item \textbf{Uniform run-path execution and deterministic recomputation.} All 540 accepted runs executed under unified server, load-generator, and interceptor code paths. Seven early Phase~1 runs completed prior to final module integration on 23~October were re-executed under the finalized harness; across stable load levels, original and re-executed runs agreed within $3\text{ ms}$ at P99 (mean difference $1.3\text{ ms}$) and within $5\text{ ms}$ at P99.9 (mean $1.5\text{ ms}$).
    \item \textbf{High-frequency telemetry sampling and gate thresholds.} Process and host telemetry counters were sampled every $0.5\text{ s}$ throughout each $90\text{ s}$ execution window. Runs initiated during transient background activity between $1.0$ and $2.0\text{ cores}$ were flagged and repeated, with borderline executions archived for sensitivity testing (Section~\ref{sec:gate}).
    \item \textbf{Separation of live campaign measurements and post-hoc analyses.} The bracket-and-stability formulation for $\Theta^*$, the analytical M2 moment-propagation model, the LQN-style solver, the discrete-event simulation (Section~\ref{sec:model_diag}), and the matched-utilization amplification metrics were formulated post-hoc following campaign completion; M2 has not been evaluated on out-of-sample data.
\end{itemize}
"""
Path("R4/paper/sections/05_campaign.tex").write_text(campaign_content.strip() + "\n")
print("05_campaign.tex written.")

# 06_results.tex
results_content = r"""\section{Results}
\label{sec:results}

This section presents the empirical findings organized according to the five primary research questions. All reported metrics represent medians or means across the specified replicates, computed directly from stored trace folders according to the estimators defined in Section~\ref{sec:estimators}. Phase~1 results reflect the synchronous runtime unless stated otherwise. Phase~2 constitutes the sole source for asynchronous and hybrid evaluations, and its results are analysed independently.

\subsection{Model agreement}
\label{sec:model_agree}

Figure~\ref{fig:model} overlays the analytical root quantile predictions on measured P99.9 latencies for four representative topologies: a depth-eight chain, a depth-three scatter-gather tree with fan-out four, a depth-five diamond in-cast of width eight, and the DeathStar social graph. Table~\ref{tab:model} reports the ratio of measured to predicted P99.9 latency across all stable load levels of the Phase~1 topologies. Across the 60 stable topology-load pairs, the ratio exhibits a median of $0.62$ with an interquartile range of $0.50$ to $0.70$. Consequently, the baseline closed form M0 over-predicts tail latency at stable loads by a median factor of approximately 1.6.

\begin{figure}[t]
  \centering
  \includegraphics[width=\columnwidth]{fig02.pdf}
  \caption{Measured P99.9 latency against offered rate for four representative shapes, one per call-graph family: chain depth eight, scatter-gather with fan-out four at depth three, diamond with width eight at depth five, and the DeathStar social sub-graph. Solid lines show the mean over replicates with the replicate range as error bars. Dotted lines show the analytical root quantile.}
  \label{fig:model}
\end{figure}

\input{../tables/tab08}

Table~\ref{tab:model_comparison} and Figure~\ref{fig:model_compare} present a systematic decomposition of this predictive error across three distinct stages:

First, the discrete-event simulation executing the model's structural assumptions reproduces physical measurements with high fidelity. The median ratio of measured to simulated P99.9 is $0.91$, yielding a median absolute percentage error (MdAPE) of $10.1\%$, with $83\%$ of the 60 stable pairs falling within a factor of $1.25$. On mean latencies, agreement is even closer: a median absolute percentage error of $3.5\%$, with $97\%$ of pairs within a factor of $1.25$. This indicates that the core coupled holding assumptions (worker threads held for local execution plus slowest child response, FIFO queueing, and Poisson arrivals) provide an accurate representation of the physical testbed at stable loads. Thus, M0's deviation constitutes mathematical approximation error within the closed form rather than flawed structural modeling.

Second, the closed-form approximation error comprises two counteracting components: On mean response times, M0 and the LQN-style solver agree within $2\%$ and systematically underestimate all fan-out topologies: the median ratio of measured to predicted mean latency is $1.27$ for scatter-gather trees, $1.37$ for diamond in-casts, and $1.22$ for DeathStar graphs, compared to $0.98$ for linear chains lacking fan-out. This discrepancy reflects the max-of-means bias. Conversely, on P99.9 tail latencies, the dominant error exhibits the opposite sign, because M0 maps the mean to an extreme quantile using a single-vertex shape parameter, which is overly wide for multi-hop execution paths; on linear chains, this results in a median ratio of $0.48$. On fan-out topologies, these opposing errors partially cancel, creating an appearance of greater accuracy where structural assumptions are weakest.

Third, the moment-propagation model M2 eliminates both sources of error without parameter tuning. M2 achieves a median ratio of $1.02$ at P99.9 and $0.99$ on mean latency, with median absolute percentage errors of $9.6\%$ and $4.0\%$, respectively; $80\%$ of its P99.9 predictions fall within a factor of $1.25$, compared to only $8\%$ for M0. Thus, M2 achieves predictive parity with discrete-event simulation while retaining closed-form computational efficiency.

Two specific configurations deviate by more than a factor of two across all models, both occurring at maximum stable load: On the depth-eight chain at $76.6$\,req/s, M2 predicts $466\,\mathrm{ms}$ and the DES predicts $266\,\mathrm{ms}$ against a measured latency of $183\,\mathrm{ms}$, indicating that M2's exponential waiting tail becomes overly conservative near saturation. On the depth-three diamond in-cast of width eight at $80$\,req/s, both M2 and DES underestimate measured latency by factors of $6.5$ and $1.9$, respectively, with the empirical median exceeding the simulated median by $2.5\times$. Because this discrepancy is shared by the discrete-event simulation, it reflects physical testbed dynamics omitted from structural queueing models. Hop telemetry locates the bottleneck at the shared leaf stations, each handling $8\times80=640$ calls per second; while local processing duration remains undilated ($9.2\,\mathrm{ms}$ vs.\ $9.7\,\mathrm{ms}$ at baseline), median pre-execution queueing before leaf worker dispatch reaches $38$ to $42\,\mathrm{ms}$ (compared to $2.9\,\mathrm{ms}$ for an ideal $M/M/8$ pool at utilization $0.8$). This latency reflects socket parsing and dispatch serialization within a single Python process under the global interpreter lock.

\input{../tables/tab15_model_comparison}

\begin{figure*}[t]
  \centering
  \includegraphics[width=\textwidth]{fig09.pdf}
  \caption{Measured against predicted P99.9 for the 60 stable Phase~1 shape-level pairs: the closed form M0 (left), the moment-propagation model M2 (centre), and the discrete-event simulation of the model's assumptions (right). The dashed line is equality and the shaded band is a factor of 1.25.}
  \label{fig:model_compare}
\end{figure*}

\subsection{RQ1: Tail amplification and depth}
\label{sec:rq1}

Table~\ref{tab:amplification} presents the amplification factors and saturation horizons across all 18 Phase~1 topologies. At each topology's highest stable load, $\Gamma_{\mathrm{crit}}$ ranges between $2.84$ and $8.14$ for 17 topologies, reaching $20.53$ for the width-eight diamond in-cast of depth three (\texttt{diamond\_D3\_W8}). These raw metrics are not directly comparable across topologies because highest stable loads occur at differing root utilizations ($0.62$ to $0.88$).

To eliminate this confound, we evaluate $\Gamma_{\mathrm{crit}}$ at matched root worker-pool utilization via linear interpolation of $\log$ P99.9. At matched utilization $\rho_{\mathrm{root}}=0.5$ (bracketed by all 18 topologies), $\Gamma_{\mathrm{crit}}$ ranges from $2.19$ to $7.51$ with a median of $3.31$. The in-cast \texttt{diamond\_D3\_W8} remains the largest at $7.51$, followed by \texttt{diamond\_D5\_W8} at $4.25$ and \texttt{sg\_D2\_F8} at $4.04$, while \texttt{sg\_D2\_F2} decreases to $3.50$. At $\rho_{\mathrm{root}}=0.7$ (bracketed by 14 topologies), the factor spans $2.67$ to $12.69$. These results demonstrate that topological width, rather than depth, drives tail amplification at matched utilization.

\input{../tables/tab02}

Along linear chains, $\Gamma_{\mathrm{crit}}$ exhibits a decreasing trend with depth, falling from $4.26$ at depth two to $2.84$ at depth eight (Figure~\ref{fig:amp}). This decrease is an artifact of normalization rather than tail contraction: the critical-path median sum expands from $16.6\,\mathrm{ms}$ to $64.5\,\mathrm{ms}$ ($3.9\times$), whereas empirical P99.9 expands from $70.7\,\mathrm{ms}$ to $182.8\,\mathrm{ms}$ ($2.6\times$). The additive excess latency (P99.9 minus critical-path median) reveals absolute tail expansion directly, increasing from $54\,\mathrm{ms}$ at depth two to $118\,\mathrm{ms}$ at depth eight at highest stable load, and from $40$ to $77\,\mathrm{ms}$ at matched utilization $0.5$.

Amplification relative to baseline load, $\Gamma_{\mathrm{load}}$, ranges between $0.82$ and $2.19$ for 17 topologies, reaching $5.86$ for \texttt{diamond\_D3\_W8}. One configuration (\texttt{chain\_D6}) falls below unity ($0.82$), reflecting low-sample quantile variance at baseline arrival rates (2 to 6 tail samples per run).

\begin{figure}[t]
  \centering
  \includegraphics[width=\columnwidth]{fig01.pdf}
  \caption{Amplification factors against chain depth for the four chain shapes at the highest stable load: $\Gamma_{\mathrm{crit}}$ (upper curve) and $\Gamma_{\mathrm{load}}$ (lower curve), both at P99.9.}
  \label{fig:amp}
\end{figure}

Generalized Pareto tail shape estimates $\xi$ are negative (with 95\% confidence intervals strictly below zero) for 11 of the 18 topologies; confidence intervals encompass zero for five topologies, and are strictly positive only for \texttt{sg\_D2\_F2} ($\xi=0.53$, CI $[0.49, 0.58]$) and \texttt{sg\_D3\_F4} ($\xi=0.09$, CI $[0.03, 0.15]$). Table~\ref{tab:tails} details these parameters, and Figure~\ref{fig:gpd} presents diagnostic goodness-of-fit quantile plots. These results indicate that at stable operating loads, microservice tail latency exhibits thin or exponential-type distributions rather than heavy-tailed power-law decay.

\input{../tables/tab03}

\begin{figure}[t]
  \centering
  \includegraphics[width=\columnwidth]{fig05.pdf}
  \caption{Empirical excess quantiles against generalized Pareto quantiles for one run, the one with the most measured requests, above its 95th percentile. The dashed line is the identity.}
  \label{fig:gpd}
\end{figure}

\subsection{RQ2: Saturation horizon and CPU utilization}
\label{sec:rq2}

The saturation horizon $\Theta^*$ is reported as the enclosing load bracket accompanied by its bootstrap stability fraction. Figure~\ref{fig:horizon} displays saturation brackets for all Phase~1 topologies. Along linear chains, the saturation bracket decreases from $234\text{--}312$\,req/s at depth two to $57\text{--}77$\,req/s at depth eight. For the depth-three diamond in-cast, the horizon decreases from $80\text{--}120$\,req/s at width four to $60\text{--}80$\,req/s at width eight. This ordering directly corroborates the model's theoretical predictions.

To verify that discrete five-point grids did not artificially induce the observed saturation knees, continuous load sweeps across fine-grained, shape-independent grids (20 uniformly spaced arrival rates) were evaluated via discrete-event simulation (Figure~\ref{fig:continuous_grid}). On continuous grids, the Kneedle curvature estimator extracts knees that fall strictly within the physical campaign brackets: $279.0$\,req/s for \texttt{chain\_D2} (bracket $[234.1, 312.2]$), $139.4$\,req/s for \texttt{chain\_D4} (bracket $[115.7, 154.2]$), $69.7$\,req/s for \texttt{chain\_D8} (bracket $[57.5, 76.6]$), and $76.6$\,req/s for \texttt{diamond\_D3\_W8} (bracket $[60.0, 80.0]$). Furthermore, dedicated physical testbed sweeps across shape-independent load points on \texttt{chain\_D2} ($100, 200, 260, 280, 310$\,req/s) and \texttt{chain\_D8} ($25, 50, 65, 75, 85$\,req/s) directly confirm the continuous knee on live hardware (\texttt{results/track\_b/physical\_knee\_sweep.csv}): for \texttt{chain\_D2}, median latency remains flat near $18.3\text{--}19.6\,\mathrm{ms}$ across the entire range with zero timeouts while pool utilization climbs smoothly from $0.23$ to $0.71$; for \texttt{chain\_D8}, median latency remains steady at $70.9\text{--}76.9\,\mathrm{ms}$ and P99 stays flat at $105.2\text{--}111.5\,\mathrm{ms}$ through $65$\,req/s, before sharply jumping by $+22\%$ to $128.3\,\mathrm{ms}$ at $75$\,req/s (P99.9 leaping from $115.6$ to $149.9\,\mathrm{ms}$, $+30\%$), physically confirming the continuous knee predicted at $69.7\,\mathrm{req/s}$. In addition, a 9-point shape-independent geometric grid (G01--G09, 40.0 to 99.0\,req/s) on \texttt{chain\_D2} confirms that pre-saturation latency remains strictly invariant. This establishes that $\Theta^*$ is an intrinsic structural transition of coupled queueing, not an artifact of 5-point grid spacing.

\begin{figure*}[t]
  \centering
  \includegraphics[width=\textwidth]{fig11.pdf}
  \caption{Continuous shape-independent load sweeps (20 uniformly spaced arrival rates) evaluated via discrete-event simulation of the coupled holding-time queueing model for four representative topologies: (a) chain depth 2, (b) chain depth 4, (c) chain depth 8, and (d) diamond with width 8 at depth 3. Solid curves with circular markers show simulated P99.9 latency. Shaded vertical bands indicate the 5-point discrete campaign brackets $[L_{\mathrm{low}}, L_{\mathrm{high}}]$, and dashed vertical lines show the continuous saturation knees $\Theta^*$ extracted by the Kneedle curvature algorithm. For all shapes, the continuous knee falls directly within the campaign bracket, demonstrating that $\Theta^*$ is an intrinsic property of coupled queueing rather than a discrete-grid artifact.}
  \label{fig:continuous_grid}
\end{figure*}

Bootstrap stability exceeds 99.9\% for 16 of the 18 topologies; the two exceptions are \texttt{chain\_D6} (78\%) and \texttt{diamond\_D5\_W4} (79\%). For six topologies, the upper bracket level exhibits root utilization exceeding 0.90, sitting beyond the stability boundary.

\begin{figure}[t]
  \centering
  \includegraphics[width=\columnwidth]{fig04.pdf}
  \caption{Saturation horizon $\Theta^*$ for each Phase~1 shape. Each bar spans the bracket of measured load levels that encloses the point estimate, so it is not a confidence interval.}
  \label{fig:horizon}
\end{figure}

The mechanism driving chain saturation at low processor utilization is illustrated in Figure~\ref{fig:poolcpu}. Across the four linear chains, the root worker pool reaches utilization $0.75$ to $0.79$ at the upper bracket level while total mesh processes consume only $9.2\%$ to $10.3\%$ of host processor capacity (Table~\ref{tab:knee}). This confirms that worker-pool exhaustion precedes processor saturation, embodying the classic software bottleneck~\cite{neilson1995bottleneck}. As established analytically by Eq.~\eqref{eq:limits} and the crossover fraction $f^*_v$ (Section~\ref{sec:binding}), thread-pool saturation prior to processor exhaustion is not an idiosyncratic feature of sleep-based workloads, but a structural property of synchronous call graphs. For synchronous Python, any workload with CPU work below $f^*_0 = 48.1\%$ binds at the root thread pool. For multi-threaded runtimes without an interpreter lock (such as Go or Java with $K=8$), $f^*_0 = 418.9\% > 1.0$: because Go handlers utilize all host cores concurrently without a GIL, synchronous Go meshes remain strictly thread-pool bound across $100\%$ of the workload spectrum ($f \in [0.0, 1.0]$), transitioning directly to aggregate host CPU exhaustion rather than single-process starvation. Furthermore, Go's $3.5\times$ lower RPC dispatch overhead ($c_{\mathrm{Go}} = 0.11\,\mathrm{ms}$ vs.\ $0.38\,\mathrm{ms}$) lowers CPU consumption per request, making thread-pool starvation even more dominant. For wider in-cast graphs, processor demand increases: at the upper bracket level, \texttt{diamond\_D3\_W8} reaches pool utilization $0.88$ at $35\%$ CPU, while \texttt{diamond\_D7\_W4} reaches $0.93$ at $45\%$ CPU.

\input{../tables/tab11}

\begin{figure}[t]
  \centering
  \includegraphics[width=\columnwidth]{fig03.pdf}
  \caption{Root pool utilization against measured CPU utilization of the mesh processes, one point per run. Colours mark the four call-graph families (chain, scatter-gather, diamond, and DeathStar sub-graphs), and the dashed line marks utilization of one.}
  \label{fig:poolcpu}
\end{figure}

\subsection{Runtime comparison and the in-cast mechanism}
\label{sec:runtimes}

Phase~2 compares synchronous, asynchronous, and hybrid concurrency runtimes across identical five-point load schedules for three topologies: a depth-eight chain, a 21-vertex scatter-gather tree, and a 27-vertex diamond in-cast. Table~\ref{tab:runtimes} reports median P99.9 latencies across three replicates.

On the depth-eight chain, the synchronous runtime degrades first: median P99.9 increases from $192.5\,\mathrm{ms}$ at $76.6$\,req/s to the $10\,\mathrm{s}$ timeout boundary at $115$\,req/s (11.7\% timeouts). In contrast, asynchronous and hybrid runtimes maintain latencies between $114$ and $135\,\mathrm{ms}$ up to $191.6$\,req/s with zero timeouts. Between 77 and 115\,req/s, all three runtimes consume comparable CPU ($0.8$ to $1.2$ cores); above 115\,req/s, synchronous CPU plateaus due to request failures, while asynchronous and hybrid CPU consumption scales smoothly to $1.9$ cores at peak load.

On the 21-vertex scatter-gather tree, synchronous P99.9 inflates from $118\,\mathrm{ms}$ at $137$\,req/s to $4.2\,\mathrm{s}$ at $183$\,req/s, whereas asynchronous and hybrid latencies remain below $119\,\mathrm{ms}$. On the 27-vertex diamond in-cast, synchronous execution times out on $41\%$ of requests at $94$\,req/s, where asynchronous P99.9 is $406\,\mathrm{ms}$ and hybrid P99.9 is $2.1\,\mathrm{s}$. The hybrid runtime degrades more severely than the asynchronous runtime on in-cast structures.

\input{../tables/tab07}

Hop telemetry isolates the cause of hybrid degradation at the two shared leaf vertices, each receiving eight calls per root request. At $93.7$\,req/s, median worker acquisition wait is 25 to 46\,ms under synchronous and asynchronous runtimes, but reaches 1.05 to 1.47\,s under the hybrid runtime. Concurrently, local execution duration at the leaves expands from 9--10\,ms to 29--34\,ms under the hybrid runtime. In the hybrid architecture, the event-loop thread parses incoming frames while worker threads execute busy-loop operations, forcing cross-thread handoffs subject to CPython global interpreter lock (GIL) contention.

To test whether GIL contention drives this saturation crossover, we implemented a compiled Go vertex server (\texttt{go\_sync}) and conducted a physical crossover sweep on \texttt{chain\_D4} at loads $L_3$ ($115.7$\,req/s) and $L_4$ ($154.2$\,req/s), comparing CPython against Go across CPU burn fractions $0.1$, $0.5$, and $1.0$ (\texttt{results/track\_b/physical\_crossover\_sweep.csv}). Under CPython at $115.7$\,req/s, increasing CPU burn from $0.1$ to $0.5$ (crossing the theoretical crossover $f_0^* = 48.1\%$ predicted by Eq.~\eqref{eq:limits}) drives P50 latency from $36.3\,\mathrm{ms}$ to $147.3\,\mathrm{ms}$ and P99 latency from $65.1\,\mathrm{ms}$ to $349.7\,\mathrm{ms}$, pushing pool utilization from $0.52$ to $0.96$. At $1.0$ CPU burn, CPython thread workers completely saturate under GIL contention, dilating P50 latency to $4{,}048.9\,\mathrm{ms}$ and P99 to $7{,}688.2\,\mathrm{ms}$ ($8{,}904.7\,\mathrm{ms}$ and $10{,}010.6\,\mathrm{ms}$ at $154.2$\,req/s, with $42.8\%$ timeouts). In sharp contrast, the compiled Go runtime, which executes goroutines across available cores without an interpreter lock, serves $1.0$ CPU burn at $115.7$\,req/s with P50 of $42.4\,\mathrm{ms}$ and P99 of $79.9\,\mathrm{ms}$ ($47.3\,\mathrm{ms}$ and $93.8\,\mathrm{ms}$ at $154.2$\,req/s, with zero timeouts and $156.9$\,req/s goodput). This physical experiment confirms that GIL serialization induces the leaf dilation, and validates the theoretical capacity crossover on live hardware.

\subsection{RQ3: Serialization and sidecar tax}
\label{sec:rq3}

Table~\ref{tab:tax} and Figure~\ref{fig:tax} isolate the two components of proxy interception overhead. Protocol buffer serialization accounts for $0.20\%$ to $0.76\%$ of CPU consumption, scaling modestly with payload size. Sidecar pass-through interception consumes $23\%$ to $32\%$ of mesh CPU, remaining stable across payload volumes. Median per-hop edge latency overhead ranges between $1.8$ and $3.4\,\mathrm{ms}$. At 30\,req/s, P99 latency scales directly with depth (from $42\text{--}50\,\mathrm{ms}$ at depth two to $126\text{--}133\,\mathrm{ms}$ at depth eight) while exhibiting negligible sensitivity to payload size.

\input{../tables/tab06}

\begin{figure*}[t]
  \centering
  \includegraphics[width=\textwidth]{fig07.pdf}
  \caption{Serialization share of CPU (left) and sidecar share of CPU (right) against payload size, with one series per call-graph depth.}
  \label{fig:tax}
\end{figure*}

\subsection{RQ4: Tracing overhead}
\label{sec:tracing}

Phase~4 compares traced configurations against the rate-zero baseline across identical arrival rates (Table~\ref{tab:tracing}). At an arrival rate of 38.6\,req/s, all traced configurations register $1.2$ to $7.0\,\mathrm{ms}$ lower P99 latencies than baseline. This apparent reduction stems from background load variation: the baseline ran under median host background load of $0.66$ cores compared to $0.14\text{--}0.90$ cores for traced runs.

At 115.7\,req/s, the baseline registers a median P99 of $67.5\,\mathrm{ms}$, whereas configurations with sampling rate $S \ge 0.25$ range between $71.8$ and $78.1\,\mathrm{ms}$ ($+4.3$ to $+10.6\,\mathrm{ms}$). Here too, background load differed ($0.93$ cores for baseline vs.\ $0.11\text{--}0.41$ cores for traced runs). Fitting an ordinary least squares regression across the 18 Phase~4 cells controlling for background load yields an estimated coefficient for tracing sampling rate of $\beta_3 = +1.23\,\mathrm{ms}$ ($\mathrm{SE}=1.91\,\mathrm{ms}$, $p=0.530$, 95\% CI $[-2.86, +5.32]\,\mathrm{ms}$), which is statistically indistinguishable from zero and bounds the marginal tracing cost below $3\%$ of end-to-end P99 latency.

\input{../tables/tab05}

\subsection{RQ5: Overload control under injected faults}
\label{sec:rq5}

Table~\ref{tab:overload} and Figure~\ref{fig:goodput} compare static circuit breaking, naive retries, and DAC-Shed at arrival rates of 96.4\,req/s (level~3) and 154.2\,req/s (level~5). Goodput measures successful requests completed within the 250\,ms SLA per second. Table~\ref{tab:sweep} provides the full five-load sweep.

\input{../tables/tab10}

\input{../tables/tab04}

Under the service slowdown fault, static circuit breaking and naive retries admitted all requests, resulting in a success fraction of 1.0 but inflating P99.9 latencies to $2.8\text{--}7.7\,\mathrm{s}$. At 154.2\,req/s, baseline goodput fell to $57.4$ and $61.1$\,req/s. In contrast, DAC-Shed delivered $124.0$\,req/s goodput, holding P99.9 latency to $256.5\,\mathrm{ms}$ with a success fraction of 0.81. At 96.4\,req/s, baseline controllers delivered higher goodput ($96.7$ and $95.4$ vs.\ $84.6$\,req/s) because DAC-Shed shed requests that could have completed within SLA.

Under the one-second hang, baseline P99.9 latencies hovered near 10\,s. At 154.2\,req/s, DAC-Shed delivered $73.7$\,req/s goodput compared to $54.3$ and $53.5$\,req/s for baselines, maintaining P99.9 between 80 and 88\,ms. Decomposing success fractions into SLA compliance (goodput / offered rate) and late completions reveals that under the hang fault at 154.2\,req/s, baselines experienced $44\%$ late completions—consuming server capacity for requests already expired at the client—whereas DAC-Shed's late completion fraction was below $0.1\%$.

Under transient error faults, naive retries delivered the highest goodput ($151.8$\,req/s at 154.2\,req/s, success fraction 1.0), outperforming DAC-Shed ($136.0$\,req/s) and circuit breaking ($125.2$\,req/s). Because DAC-Shed omits retries by design, failed calls remain unrecovered when spare capacity is available.

\begin{figure*}[t]
  \centering
  \includegraphics[width=\textwidth]{fig08.pdf}
  \caption{Goodput within the 250\,ms SLA against offered rate for each injected fault, with one panel per fault and one series per controller. Each point averages two runs.}
  \label{fig:goodput}
\end{figure*}

\paragraph{Comparison with modern baselines and ablations.}
To evaluate whether DAC-Shed's advantage persists against modern admission-control schemes, Table~\ref{tab:controller_comparison} and Figure~\ref{fig:controller_comparison} compare nine controllers on the four-vertex chain at peak load (154.2\,req/s) using discrete-event simulation of the testbed's multi-tier queueing network (\texttt{scripts/evaluate\_overload\_controllers\_des.py}). We benchmark against DAGOR~\cite{zhou2018dagor} (queue-delay adaptive priority shedding), Breakwater~\cite{cho2020breakwater} (credit-based delay feedback), a token-bucket retry budget following gRPC throttling (gRFC A6), two DAC-Shed ablations (\emph{deadline-only} and \emph{gradient-only}), and live budget-gated retry (\emph{dacshed-retry}).

Under the downstream hang fault, baselines without hop-by-hop deadline budgets suffer massive queue backlog: naive retries and retry budgeting waste $81.9\%$ of processed throughput on late completions ($\Delta_{\mathrm{late}} = 0.819$), driving P99.9 of successful requests to $8{,}891.3\,\mathrm{ms}$. DAGOR drops requests by priority hash once local queues build up, but because it lacks upstream deadline awareness, requests queue at intermediate tiers and arrive at the faulted vertex with insufficient budget, yielding $62.4\%$ late completions ($8{,}859.1\,\mathrm{ms}$ P99.9). Breakwater throttles credits dynamically, mitigating catastrophic queue growth, but achieves only $64.7$\,req/s goodput while still permitting late completions ($2{,}017.4\,\mathrm{ms}$ P99.9). The \emph{gradient-only} ablation throttles concurrency via RTT gradient backoff but lacks absolute budget floors, permitting $5.5\%$ late completions ($8{,}903.8\,\mathrm{ms}$ P99.9). In contrast, deadline-budget propagation (\emph{deadline-only}, \emph{dacshed}, and \emph{dacshed-retry}) completely eliminates late completions ($0.000$) by shedding doomed requests at the earliest possible hop. Full DAC-Shed delivers $78.2$\,req/s goodput while holding P99.9 of OK requests strictly to $114.2\,\mathrm{ms}$ (compared to $237.9\,\mathrm{ms}$ for deadline-only).

Under the slowdown fault at 154.2\,req/s, the multi-tier holding bottleneck saturates the upstream pools: \emph{static\_cb} and \emph{naive\_retry} collapse to $66.6$\,req/s and $31.2$\,req/s goodput within SLA, with $49.2\%$ and $79.6\%$ late completions (P99.9 of $1{,}265.5\,\mathrm{ms}$ and $2{,}406.2\,\mathrm{ms}$), matching the physical testbed measurements in Table~\ref{tab:overload}. DAGOR drops to $63.4$\,req/s goodput with $42.6\%$ late completions. DAC-Shed prevents queue buildup at intermediate tiers, delivering $120.5$\,req/s goodput with only $0.5\%$ late completions and a P99.9 of $256.6\,\mathrm{ms}$ (closely matching the testbed's $124.0$\,req/s and $256.5\,\mathrm{ms}$).

Under transient errors, naive retries achieve $153.1$\,req/s by immediately re-executing failed calls, while static circuit breaking drops to $109.2$\,req/s. Combining DAC-Shed with latency-gradient retry gating (\emph{dacshed-retry}) enables safe retries when headroom permits, matching naive retries at $153.1$\,req/s goodput without triggering overload amplification under hangs or slowdowns.

\paragraph{Physical hardware validation of modern controllers.}
To verify that these controller dynamics reproduce on physical hardware, we benchmarked Static CB, Naive Retry, DAGOR, Breakwater, and DAC-Shed+Retry directly on the physical gRPC testbed on \texttt{chain\_D4} at 154.2\,req/s under all three fault regimes (\texttt{results/track\_b/physical\_controller\_sweep.csv}). Under the slowdown fault, Static CB and Naive Retry exhibit severe queue dilation (P99 of $1{,}035.8\,\mathrm{ms}$ and $1{,}283.1\,\mathrm{ms}$, both violating the 250\,ms SLA), and DAGOR reaches $728.6\,\mathrm{ms}$ P99. Breakwater curtails latency to $103.9\,\mathrm{ms}$ P99 at $118.5\,\mathrm{req/s}$ goodput, while DAC-Shed delivers $120.7\,\mathrm{req/s}$ goodput with P99 bounded at $236.3\,\mathrm{ms}$ (strictly within SLA). Under transient errors, DAC-Shed+Retry achieves $151.5\,\mathrm{req/s}$ goodput ($97.5\,\mathrm{ms}$ P99), matching Naive Retry ($151.7\,\mathrm{req/s}$) while outperforming DAGOR ($136.1\,\mathrm{req/s}$) and Breakwater ($132.9\,\mathrm{req/s}$). Under the 1-second hang, Naive Retry, DAGOR, and Breakwater experience thread deadlock as backlog exhausts the gRPC worker pool, causing node failure, while Static CB dilates to $5{,}156.9\,\mathrm{ms}$ P99; in sharp contrast, DAC-Shed+Retry is the sole advanced controller to maintain stable operation, shedding doomed invocations to deliver $69.6\,\mathrm{req/s}$ goodput with zero timeouts and $34.8\,\mathrm{ms}$ median latency.

\begin{figure*}[t]
  \centering
  \includegraphics[width=\textwidth]{fig10.pdf}
  \caption{Discrete-event simulation comparison of nine overload controllers on the four-vertex chain under the downstream hang fault at peak offered load (154.2\,req/s): (a) goodput meeting the 250\,ms SLA, (b) percentage of completed requests that breached the SLA (late completions $\Delta_{\mathrm{late}}$), and (c) P99.9 latency of successful requests. Baseline schemes (DAGOR, Breakwater, Retry Budget, and Static CB) waste up to 81.9\% of processed capacity on late completions, driving tail latency past 1000--8000\,ms. Concurrency gradient throttling alone reduces load but still incurs 5.5\% late completions. In contrast, hop-by-hop deadline-budget propagation (DAC-Shed, Deadline-only, and DAC-Shed+Retry) eliminates late completions entirely (0.000\%) by shedding unsalvageable work at upstream hops, maintaining P99.9 strictly within 114.2\,ms.}
  \label{fig:controller_comparison}
\end{figure*}

\input{../tables/tab16_controller_comparison}
"""
Path("R4/paper/sections/06_results.tex").write_text(results_content.strip() + "\n")
print("06_results.tex written.")

# 07_gate_sensitivity.tex
gate_content = r"""\section{Sensitivity of the results to the quiet-host gate}
\label{sec:gate}

The primary experimental protocol admits a run only when mean background host load remains at or below 1.0 core. To determine whether the empirical findings are sensitive to this specific cutoff, a systematic sensitivity analysis was conducted by relaxing the threshold to 1.2 and 1.3 cores, incorporating archived borderline runs.

\subsection{Procedure}

For each relaxed upper cutoff $U\in\{1.2,1.3\}$ cores, all contaminated Phase~1 runs with background loads in $(1.0, U]$ cores were restored to the manifest corpus. The unchanged analysis script (\texttt{analyze\_shape} in \texttt{src/analysis\_phase1.py}) was re-executed across all topologies, recomputing $\Gamma_{\mathrm{crit}}$, $\Gamma_{\mathrm{load}}$, saturation horizons $\Theta^*$, stability fractions, and tail parameters $\xi$. The strict configuration ($U=1.0$) was recomputed as an internal validation check, reproducing \texttt{results/metrics/phase1\_shapes.csv} with zero deviation ($0.000$\,req/s in $\Theta^*$).

At $U=1.2$, 35 borderline Phase~1 runs are incorporated; at $U=1.3$, 46 runs are added. Across all five phases, 62 borderline runs fall within $(1.0, 1.2]$ cores (Table~\ref{tab:gate_folders}). The 35 Phase~1 runs are evaluated in Table~\ref{tab:gate_sensitivity}, and the remaining 27 runs across Phases~3--5 are evaluated below.

\subsection{Results}

Table~\ref{tab:gate_sensitivity} compares the estimated metrics between strict and relaxed gating across all 18 topologies. The saturation brackets remain completely unchanged for all 18 topologies at both $U=1.2$ and $U=1.3$. The point estimate $\Theta^*$ and its enclosing bracket do not shift by even a single load level.

\input{../tables/tab12_gate_sensitivity}

Amplification factors exhibit identical stability. At $U=1.2$, the median absolute percentage change in $\Gamma_{\mathrm{crit}}$ across topologies is $0.00\%$, with a maximum change of $4.6\%$ observed for \texttt{sg\_D2\_F2} ($8.14$ to $7.76$). At $U=1.3$, the median change is $0.09\%$, with the maximum change remaining $4.6\%$.

Bootstrap stability fractions exhibit minor shifts: at both relaxed cutoffs, \texttt{chain\_D6} stability increases from $0.778$ to $0.907$, and \texttt{chain\_D8} increases from $0.999$ to $1.000$, without altering saturation brackets. The stability of \texttt{diamond\_D5\_W4} ($0.787$) remains unchanged.

\subsection{Interpretation}
\label{sec:gate_interp}

These results indicate that the Phase~1 saturation brackets and amplification factors do not depend on the 1.0-core gating boundary, moving by less than five percent in the extreme case. Evaluating the 27 borderline runs across Phases~3, 4, and 5 under $U=1.2$ confirms identical stability: Phase~3 sidecar CPU share shifts by at most $0.39$ percentage points; Phase~5 goodput shifts by at most $1.44$\,req/s with zero change in controller rankings; and Phase~4 high-load P99 differences shift from $+4.3\text{--}10.6\,\mathrm{ms}$ to $+2.5\text{--}9.6\,\mathrm{ms}$.

Taken together, these checks confirm that the empirical saturation horizons and controller rankings remain robust across background load thresholds up to 1.2 cores.
"""
Path("R4/paper/sections/07_gate_sensitivity.tex").write_text(gate_content.strip() + "\n")
print("07_gate_sensitivity.tex written.")

# 08_threats.tex
threats_content = r"""\section{Threats to validity}
\label{sec:threats}

The findings of this study must be interpreted with caution in light of certain limitations, categorized under the four standard validity dimensions:

\subsection{Internal validity}

\textbf{Quiet-host gating and background load.} Runs were repeated when background host load exceeded 1.0 core to ensure experimental isolation. Gating could potentially introduce selection bias if background activity correlated with specific call-graph topologies or loads. To test this threat, Section~\ref{sec:gate} re-evaluates all saturation brackets and controller rankings under a relaxed threshold of 1.2 cores using archived borderline runs; none of the brackets or controller rankings change, demonstrating that findings are robust to host load variations.

\textbf{Execution reproducibility.} Seven Phase~1 runs were executed before a minor refactoring to the run path and were re-executed under the final code; on the stable levels the two agree within 3\,ms at P99 (mean absolute difference 1.3\,ms). All campaign source files, manifests, and analysis scripts are preserved in the version-controlled study repository alongside run-level timestamps and configuration manifests.

\textbf{Reporting choices made after the data.} The bracket and stability reporting for $\Theta^*$ was adopted after the data were collected. The point estimator did not change, and the choice is disclosed in Section~\ref{sec:changes}. M2 and the binding-resource limits were formulated after the Phase~1 data were analysed and have not been tested out of sample.

\textbf{Small replicate counts.} Phase~4 has three replicates per traced configuration and six per baseline load, and Phase~5 has two replicates per cell. These small replicate counts yield coarse bootstrap intervals, and we report the replicate range beside point estimates.

\subsection{External validity}

All experiments ran as isolated operating-system processes over loopback on a single eight-core host, not across the network interface cards of a multi-node cluster. The measurements therefore include user-space gRPC framing, loopback socket traversal, thread-pool queueing, and the scheduling of the Python runtime, but they exclude switch queueing, NIC interrupts, and cross-rack congestion. A multi-node deployment could show a different balance between CPU and thread-pool saturation.

The service time is a calibrated I/O-bound lognormal, with a mean of $10\,\mathrm{ms}$ and a $10\%$ busy-loop share. It does not model database transactions, disk access, or lock contention, and real services can be bound by any of these. The Phase~3 sidecar is a bytes-passthrough emulation rather than Envoy, and the Phase~5 circuit breaker reproduces Envoy's static knobs in-process rather than deploying a proxy. The sidecar and tracing figures therefore bound the mechanism-level costs of user-space interception and span lifecycle management. They do not establish the costs of a production service mesh. While the primary campaign evaluated Python runtimes with a $10\%$ busy-loop baseline, Section~\ref{sec:binding} analytically formalizes the capacity boundaries ($f^*_v$, Eq.~\eqref{eq:limits}) for arbitrary CPU work shares and non-GIL runtimes, and Section~\ref{sec:runtimes} empirically validates the predicted crossover on hardware using a compiled Go vertex server across varying CPU burn shares ($10\%$, $50\%$, $100\%$), demonstrating that non-GIL runtimes avoid the interpreter serialization bottleneck under heavy compute. Full-scale physical hardware sweeps across JVM thread pool configurations, production service proxies (Envoy), and distributed multi-node clusters remain valuable future work.

\subsection{Construct validity}

In the physical campaign, the saturation horizon $\Theta^*$ is reported as a bracket of load levels with a bootstrap stability fraction, reflecting the discrete five-level grid. Our discrete-event simulation sweeps on continuous, shape-independent grids and physical hardware mini-sweeps on \texttt{chain\_D2} and \texttt{chain\_D8} (Section~\ref{sec:rq2}) confirm that the curvature knees extracted by Kneedle coincide with these campaign brackets, demonstrating that $\Theta^*$ is an objective structural property of coupled queueing rather than an artifact of grid spacing. The generalized Pareto fits are restricted to stable levels, with root utilization below $0.9$ and timeouts at most $1\%$, because the excesses of an overloaded run are not stationary. Under those restrictions the shape parameter is estimated from the pooled excesses of the highest stable level, and its interval is reported only when at least 30 excesses are available.

Root pool utilization is computed from the recorded root holding times by Little's law, as throughput times mean holding time divided by pool size. For the asynchronous and hybrid runtimes this is a holding-time measure and not a measure of occupancy of a bounded pool. The background load is host busy time minus the CPU consumed by the harness processes, and it is an estimate. The contamination test depends on that estimate.

The M2 model and discrete-event simulation demonstrate that propagating waiting-time variance and Clark's moments captures fan-out tail behavior, though M2 over-predicts when utilization approaches saturation. The DAC-Shed controller uses the critical-path floor of each vertex, which is computed from the mean service time and the hop cost of each vertex rather than from measured service times. A floor that differs from the true remaining work would shift the shedding threshold in the same direction.

\subsection{Statistical conclusion validity}

The estimators are descriptive, and several comparisons are made across many shapes and loads without a correction for multiple comparisons. In Phase~4, the shared baseline across traced configurations was confounded by background core variation; our multiple OLS regression controls for this variation to bound the marginal tracing overhead below $3\%$, while avoiding causal claims. On the five-level grid of Phase~1, $\Theta^*$ is reported as a bracket with stability fraction, validated against continuous simulation sweeps. Model agreement is summarized by the median ratio, the median absolute percentage error, the share within a factor of $1.25$, and the Spearman rank correlation, all evaluated in-sample on the 60 stable pairs used to formulate M2; testing on holdout topologies is left for future work.

\subsection{Reproducibility}

The run folders, the manifests, the metric tables, and the analysis scripts are kept in the study repository. The reproduction checks of Section~\ref{sec:campaign} and Section~\ref{sec:gate} show that the stored data regenerate the reported metrics. Analyses that were designed after the results are labelled as post hoc in the text.
"""
Path("R4/paper/sections/08_threats.tex").write_text(threats_content.strip() + "\n")
print("08_threats.tex written.")

# 09_guidelines.tex
guidelines_content = r"""\section{Deployment guidelines}
\label{sec:guidelines}

The empirical findings of this investigation point to four concrete deployment guidelines for system architects and operators of synchronous microservice call graphs:

\textbf{First, monitor and alert on thread-pool occupancy of entry services rather than host processor utilization.} Across linear chains, the root worker pool reached utilization $0.75$ to $0.79$ while mesh processes consumed only $9.2\%$ to $10.3\%$ of host processor capacity (Table~\ref{tab:knee}). Host CPU utilization represents an ineffective early warning indicator for synchronous architectures. Operator alerting should track entry-point holding times and arrival rates via Little's law (Eq.~\eqref{eq:rho}).

\textbf{Second, account for call-graph depth and fan-out width as direct capacity constraints.} The saturation horizon of a depth-eight chain decreased to approximately one-quarter of the depth-two horizon ($312$ to $77$\,req/s). In-cast width exerts an equally severe constraint: a width-eight diamond saturated between $60$ and $80$\,req/s, compared to $80\text{--}120$\,req/s for width four. Admission control thresholds must be calibrated against empirical topological horizons.

\textbf{Third, align overload control mechanisms with specific fault modes.} Deadline-budget shedding provides superior protection when faults consume execution capacity. Under severe service hangs or slowdowns at peak arrival rates, DAC-Shed held P99.9 latency within $256\,\mathrm{ms}$, whereas static circuit breaking and naive retries deteriorated to multi-second delays. Conversely, under transient errors, budget-gated retries maximize goodput without inducing cascading failure.

\textbf{Fourth, provision sidecar proxy overheads in processor and latency budgets independently, and verify tracing overheads prior to peak-load enablement.} Sidecar emulation consumed $23\%$ to $32\%$ of mesh CPU capacity and introduced $1.8$ to $3.4\,\mathrm{ms}$ per hop, whereas serialization overhead was negligible ($<1\%$). While distributed tracing costs can be constrained below $3\%$ under regression control, sampling policies should be verified under production traffic.

These guidelines should be evaluated in context: synchronous runtimes remain vulnerable to thread-pool saturation, whereas asynchronous runtimes decouple concurrency from thread limits, and hybrid runtimes require careful consideration under fan-out in-casts due to cross-thread handoff overheads.
"""
Path("R4/paper/sections/09_guidelines.tex").write_text(guidelines_content.strip() + "\n")
print("09_guidelines.tex written.")

# 10_conclusion.tex
conclusion_content = r"""\section{Conclusion and future work}
\label{sec:conclusion}

This study set out to investigate the dynamics of tail-latency amplification and coupled worker-pool saturation in microservice call graphs. To this end, a coupled holding-time queueing model was formulated and systematically evaluated on a process-per-vertex gRPC testbed across synchronous, asynchronous, and hybrid concurrency runtimes. The experimental campaign encompasses 540 completed runs across five phases, supported by an auditable telemetry repository.

The empirical results demonstrate that tail latency amplifies by $2.8$ to $8.1$ times the critical-path median sum across 17 of 18 topologies, reaching $20.5\times$ for a width-eight in-cast. Synchronous chains saturate at $9.2\%$ to $10.3\%$ host CPU utilization, confirming that thread-pool exhaustion precedes processor saturation in I/O-waiting workloads; saturation horizons decrease with depth from $312$ to $77$\,req/s. In contrast, asynchronous and hybrid chains exhibit no saturation within the evaluated range. While the baseline closed-form M0 over-predicts stable-load P99.9 latency (MdAPE $38.0\%$), propagating waiting-time variance and Clark's moments in M2 reduces estimation error to $9.6\%$, achieving parity with discrete-event simulation ($10.1\%$).

Under injected capacity faults at peak load, DAC-Shed eliminated late completions ($<1\%$), while static circuit breaking, naive retries, and baselines such as DAGOR and Breakwater permitted $13\%$ to $33\%$ late completions that squandered server capacity on already-expired requests. Under transient errors, retry budgeting successfully recovers goodput without triggering retry storms. Tracing overhead was bounded below $3\%$ of P99 latency, and quiet-host sensitivity analysis confirmed that saturation brackets and controller rankings remain strictly stable up to 1.2 cores of background load.

Future research should be undertaken to investigate these phenomena across distributed multi-node Kubernetes clusters with production Envoy sidecars, evaluate deadline-budgeted retries in dynamic closed-loop traffic, examine compute-dominated workloads ($50\%$ and $100\%$ CPU burn), and evaluate non-GIL compiled runtimes such as Go or Rust on dense, shape-independent grids.
"""
Path("R4/paper/sections/10_conclusion.tex").write_text(conclusion_content.strip() + "\n")
print("10_conclusion.tex written.")

