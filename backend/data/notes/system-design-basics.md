# System Design Basics: Interview Notes

## How to approach a system design interview
1. **Clarify requirements**: functional (what it does) and non-functional (scale, latency, availability, consistency).
2. **Estimate**: requests per second, read/write ratio, storage per year, bandwidth.
3. **API**: define the main endpoints or operations.
4. **Data model**: entities, relationships, choice of storage.
5. **High-level design**: clients, load balancer, services, databases, caches, queues.
6. **Deep dives**: the hardest parts, such as hot keys, fan-out or consistency.
7. **Trade-offs and bottlenecks**: what fails first and how you would fix it.

## Scaling
- **Vertical scaling** means a bigger machine: simple, but limited and a single point of failure.
- **Horizontal scaling** means more machines behind a load balancer; it requires stateless services.
- Keep web servers stateless: store sessions in Redis or use signed tokens.

## Databases
- **Replication**: a primary handles writes, read replicas handle reads; replication lag causes stale reads.
- **Sharding**: split data across databases by a shard key such as user_id. A good key spreads load evenly and keeps related data together. Cross-shard queries and resharding are hard; consistent hashing reduces data movement.
- **SQL vs NoSQL**: choose based on data model, query patterns, consistency needs and scale.

## Caching
- Cache layers: browser, CDN, application cache (Redis, Memcached), database buffer cache.
- **Cache-aside**: read cache, on miss read DB and fill cache. **Write-through**: write cache and DB together. **Write-back**: write cache, flush to DB later.
- Eviction: LRU, LFU, TTL-based expiry.
- Problems: stale data, **cache stampede** (many requests rebuild an expired hot key at once; fix with locks or early refresh), cache penetration (repeated queries for missing keys; fix with negative caching or Bloom filters).

## Asynchronous processing
- **Message queues** (RabbitMQ, SQS) and **logs** (Kafka) decouple producers and consumers, smooth spikes and enable retries.
- Delivery is usually at-least-once, so consumers must be **idempotent**.
- Use **dead-letter queues** for messages that keep failing.

## Reliability
- Remove single points of failure with redundancy across servers and availability zones.
- Use **timeouts, retries with exponential backoff and jitter**, and **circuit breakers** for calls to other services.
- **Rate limiting** protects services: token bucket, leaky bucket, fixed or sliding windows.
- Monitor with metrics, logs and traces; alert on symptoms users feel (latency, error rate).

## Consistency
- **CAP**: during a network partition, choose consistency or availability.
- **Eventual consistency**: replicas converge over time; suitable for likes and feeds, not for bank balances.
- **Quorums**: with N replicas, reading R and writing W where R + W > N gives strongly consistent reads.
