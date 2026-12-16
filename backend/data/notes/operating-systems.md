# Operating Systems: Interview Notes

## Processes and threads
A **process** is a running program with its own virtual address space, open files and other resources. A **thread** is a path of execution inside a process. Threads in one process share heap memory, code and open files, but each thread has its own stack, program counter and registers.

- Creating a thread is cheaper than creating a process, and switching between threads of the same process is cheaper than a full process context switch because the address space does not change.
- Shared memory makes communication easy but requires synchronization (mutexes, semaphores, condition variables) to avoid **race conditions**.
- Processes are isolated: a crash in one does not corrupt another. Inter-process communication uses pipes, sockets, shared memory segments or message queues.

## CPU scheduling
The scheduler decides which ready process or thread runs next.
- **FCFS**: simple, but short jobs can wait behind long ones (convoy effect).
- **Shortest Job First**: minimises average waiting time but needs to know or estimate burst times, and can starve long jobs.
- **Round Robin**: each task gets a time quantum; fair and responsive. Too small a quantum wastes time on context switches.
- **Priority scheduling**: can starve low-priority tasks; **aging** gradually raises the priority of waiting tasks.
- Modern kernels use multilevel feedback queues or fair schedulers such as Linux CFS/EEVDF.

## Synchronization
- A **critical section** is code that accesses shared data; only one thread should run it at a time.
- A **mutex** provides mutual exclusion and is owned by the thread that locked it.
- A **semaphore** is a counter; a counting semaphore can allow up to N threads into a section, and a binary semaphore behaves like a lock without ownership.
- Classic problems: producer-consumer (bounded buffer), readers-writers, dining philosophers.

## Deadlock
A deadlock needs all four Coffman conditions: mutual exclusion, hold and wait, no preemption, and circular wait.
- **Prevention** breaks a condition, most often circular wait through a global lock ordering.
- **Avoidance** checks each request against a safe state, as in the Banker's algorithm.
- **Detection and recovery** lets deadlocks happen, finds cycles in a wait-for graph, then kills or rolls back a process.
- **Livelock** is when threads keep changing state in response to each other without making progress. **Starvation** is when a thread never gets the resource it needs.

## Memory management
- **Virtual memory** gives each process its own address space, mapped to physical memory by page tables.
- **Paging** splits memory into fixed-size pages and frames and avoids external fragmentation. The **TLB** caches recent translations.
- A **page fault** happens when a page is not in RAM; the OS loads it from disk. Replacement policies include FIFO, LRU and Clock. **Belady's anomaly** means FIFO can get more faults with more frames.
- **Thrashing** happens when processes spend more time paging than executing because their working sets do not fit in memory.
- **Segmentation** splits memory into variable-size logical segments, which can cause external fragmentation.
