# DevOps: Top 30 Interview Questions

## Docker

### 1. What is the difference between a Docker image and a container?
**Answer:** An image is a read-only template that holds your application, its dependencies and file system, built in layers from a Dockerfile. A container is a running (or stopped) instance of an image, with its own thin writable layer, process space and network settings. You can start many containers from the same image, just as you can create many objects from one class. When a container is removed, anything written to its writable layer is lost unless it was stored in a volume.
**Example:**
```bash
docker build -t myapp:1.0 .          # build an image
docker run -d --name web1 myapp:1.0  # start a container from it
docker run -d --name web2 myapp:1.0  # a second container from the same image
docker ps                            # list running containers
docker images                        # list images
```
**Common mistake:** Saying a container is a lightweight virtual machine; containers share the host kernel and are isolated processes, not full VMs.

### 2. How do Dockerfile layers and build caching work?
**Answer:** Instructions such as RUN, COPY and ADD each create a layer of file system changes. When you rebuild, Docker reuses a cached layer if the instruction and its inputs have not changed, but once one layer changes, every layer after it is rebuilt. So you should put rarely changing steps first, for example copy only the dependency file and install dependencies, then copy the rest of the source code. A `.dockerignore` file keeps things like `.git` and `node_modules` out of the build context. With BuildKit you can also use cache mounts to keep package manager caches between builds.
**Example:**
```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
COPY . .
CMD ["python", "main.py"]
```
**Common mistake:** Writing `COPY . .` before installing dependencies, so every code change reinstalls all packages.

### 3. What is a multi-stage build and why use it?
**Answer:** A multi-stage build uses several FROM statements in one Dockerfile. Early stages contain the full toolchain, such as compilers, build tools and dev dependencies, and the final stage copies only the built output it needs using `COPY --from`. The result is a much smaller final image with fewer packages, which means faster pulls and a smaller attack surface. It also keeps the build steps inside one file instead of separate scripts.
**Example:**
```dockerfile
FROM golang:1.23 AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/app .

FROM gcr.io/distroless/static-debian12
COPY --from=build /out/app /app
USER nonroot
ENTRYPOINT ["/app"]
```
**Common mistake:** Shipping the build stage (with compilers and source code) as the production image.

### 4. What is the difference between volumes and bind mounts in Docker?
**Answer:** Both let data live outside the container's writable layer so it survives when the container is removed. A named volume is created and managed by Docker in its own storage area, which makes it portable and the preferred choice for databases and other persistent data. A bind mount maps a specific path on the host into the container, which is handy in development for live code reloading, but it depends on the host's directory layout and permissions. There is also tmpfs, which stores data in memory only.
**Example:**
```bash
# Named volume for database data
docker volume create pgdata
docker run -d -v pgdata:/var/lib/postgresql/data postgres:17

# Bind mount for local development
docker run -d -v "$(pwd)/src:/app/src" myapp:dev
```
**Common mistake:** Running a database container with no volume, then losing all data when the container is recreated.

## Kubernetes

### 5. What are Pods, Deployments and Services in Kubernetes?
**Answer:** A Pod is the smallest deployable unit: one or more containers that share a network namespace (same IP) and can share volumes. Pods are temporary and get new IPs when they are recreated. A Deployment manages a ReplicaSet that keeps the desired number of identical Pods running and handles rolling updates and rollbacks. A Service gives a stable virtual IP and DNS name in front of a changing set of Pods, chosen by a label selector, and load-balances traffic between them.
**Example:**
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels: { app: web }
  template:
    metadata:
      labels: { app: web }
    spec:
      containers:
        - name: web
          image: myorg/web:1.4.2
          ports: [{ containerPort: 8080 }]
---
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector: { app: web }
  ports: [{ port: 80, targetPort: 8080 }]
```
**Common mistake:** Creating bare Pods in production; nothing recreates them if they die, so use a Deployment or another controller.

### 6. What is the difference between liveness, readiness and startup probes?
**Answer:** A liveness probe checks whether the container is still healthy; if it fails repeatedly, the kubelet restarts the container. A readiness probe checks whether the container can serve traffic right now; if it fails, the Pod is removed from Service endpoints but is not restarted. A startup probe is for slow-starting apps: while it has not yet succeeded, liveness and readiness checks are held back, so the app is not killed during startup. Liveness checks should be cheap and should not depend on external systems like the database, or one database outage can restart every Pod.
**Example:**
```yaml
startupProbe:
  httpGet: { path: /healthz, port: 8080 }
  failureThreshold: 30
  periodSeconds: 5
livenessProbe:
  httpGet: { path: /healthz, port: 8080 }
  periodSeconds: 10
readinessProbe:
  httpGet: { path: /ready, port: 8080 }
  periodSeconds: 5
```
**Common mistake:** Making the liveness probe check downstream dependencies, which causes restart storms when a shared dependency has a problem.

### 7. What are the Kubernetes Service types, and what is an Ingress?
**Answer:** ClusterIP, the default, exposes a Service only inside the cluster. NodePort opens the same port on every node and forwards it to the Service. LoadBalancer asks the cloud provider to create an external load balancer for the Service. ExternalName maps a Service to an external DNS name. An Ingress is a separate resource with HTTP routing rules (host names, paths, TLS) that an Ingress controller, such as ingress-nginx, implements, so many Services can share one entry point. The newer Gateway API is the more expressive successor to Ingress.
**Example:**
```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web
spec:
  ingressClassName: nginx
  tls:
    - hosts: [app.example.com]
      secretName: app-tls
  rules:
    - host: app.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service: { name: web, port: { number: 80 } }
```
**Common mistake:** Creating an Ingress resource and expecting it to work without an Ingress controller installed in the cluster.

### 8. What is the difference between a ConfigMap and a Secret?
**Answer:** Both store configuration that you inject into Pods as environment variables or mounted files, so the same image can run in different environments. A ConfigMap is for non-sensitive settings such as feature flags or URLs. A Secret is meant for sensitive data such as passwords and tokens; it is handled more carefully (for example, it can be restricted with RBAC and kept in memory on nodes), but by default its values are only base64-encoded, not encrypted. For real protection, enable encryption at rest for etcd, limit access with RBAC, and often use an external secret manager through a tool like External Secrets Operator.
**Example:**
```bash
kubectl create configmap app-config --from-literal=LOG_LEVEL=info
kubectl create secret generic db-creds --from-literal=password='S3cr3t!'
kubectl get secret db-creds -o jsonpath='{.data.password}' | base64 -d
```
**Common mistake:** Believing base64 encoding is encryption and committing Secret YAML files to Git.

## CI/CD

### 9. What is the difference between Continuous Integration, Continuous Delivery and Continuous Deployment?
**Answer:** Continuous Integration (CI) means developers merge small changes into the main branch often, and every change is automatically built and tested so problems are found early. Continuous Delivery extends this so every change that passes the pipeline is always in a releasable state, but the release to production needs a manual approval. Continuous Deployment goes one step further and releases every passing change to production automatically, with no human step. Continuous Deployment needs strong automated tests, monitoring and a fast rollback.
**Example:**
```text
commit -> build -> unit tests -> integration tests -> build image -> deploy to staging
       |---------------- CI ----------------|
       |------------------ Continuous Delivery ----------------| -> [manual approve] -> prod
       |------------------ Continuous Deployment --------------| -> prod (automatic)
```
**Common mistake:** Using "continuous delivery" and "continuous deployment" as if they mean the same thing; the difference is the manual approval before production.

### 10. What is the difference between blue-green and canary deployments?
**Answer:** In a blue-green deployment you run two full environments: blue is live and green gets the new version. After testing green, you switch all traffic to it at once, and rolling back is just switching traffic back to blue. In a canary deployment you send a small share of traffic, such as 5%, to the new version, watch error rates and latency, and increase the share step by step if it looks healthy. Blue-green gives a fast, clean switch but needs double capacity; canary limits the blast radius of a bad release but takes longer and needs good metrics. Rolling updates, the Kubernetes default, replace instances gradually without a separate environment.
**Example:**
```text
Blue-green:  [LB] -> blue v1 (100%)   ==switch==>   [LB] -> green v2 (100%)
Canary:      v1 95% / v2 5%  ->  v1 75% / v2 25%  ->  v2 100%   (stop and roll back if errors rise)
```
**Common mistake:** Forgetting that both versions run at the same time, so database schema changes must work with both the old and the new code.

### 11. What stages would you include in a typical CI/CD pipeline?
**Answer:** A typical pipeline checks out the code, installs dependencies with caching, runs linting and formatting checks, and runs unit tests. It then runs security checks such as dependency and container image scanning, builds a versioned artifact or Docker image, and pushes it to a registry. Next it deploys to staging, runs integration or smoke tests, and finally promotes the same artifact to production, often with an approval gate. Fast checks should run first so developers get feedback quickly.
**Example:**
```yaml
# .github/workflows/ci.yml
name: ci
on:
  push: { branches: [main] }
  pull_request:
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - run: pip install -r requirements.txt
      - run: ruff check .
      - run: pytest -q
```
**Common mistake:** Rebuilding the artifact separately for each environment instead of building once and promoting the same tested artifact.

### 12. How do you handle secrets in a CI/CD pipeline?
**Answer:** Never put secrets in the repository or hard-code them in workflow files. Store them in the CI system's secret store, such as GitHub Actions secrets scoped to a repository or environment, or in a secret manager like AWS Secrets Manager or HashiCorp Vault. For cloud access, prefer short-lived credentials through OIDC federation instead of long-lived access keys. Give each pipeline only the permissions it needs, protect production secrets with environment approvals, and make sure secrets are not printed in logs.
**Example:**
```yaml
permissions:
  id-token: write      # allow requesting an OIDC token
  contents: read
steps:
  - uses: aws-actions/configure-aws-credentials@v4
    with:
      role-to-assume: arn:aws:iam::123456789012:role/deploy-role
      aws-region: us-east-1
  - run: ./deploy.sh
    env:
      API_TOKEN: ${{ secrets.API_TOKEN }}
```
**Common mistake:** Storing long-lived AWS access keys as CI secrets when OIDC with a short-lived role is available.

## Git

### 13. What is the difference between git merge and git rebase?
**Answer:** `git merge` combines two branches by creating a merge commit that has two parents, so the full history and the branch structure are kept. `git rebase` replays your commits on top of another branch, creating new commits with new hashes, which gives a straight, linear history. Rebase is good for cleaning up and updating your own feature branch before opening a pull request. The golden rule is never to rebase commits that others have already pulled from a shared branch, because rewriting that history causes confusing conflicts for them.
**Example:**
```bash
# Merge main into a feature branch (keeps history, adds a merge commit)
git switch feature
git merge main

# Rebase a feature branch onto main (linear history)
git switch feature
git rebase main
git push --force-with-lease     # needed after rewriting a pushed branch
```
**Common mistake:** Rebasing a shared branch like main and force-pushing it, which breaks everyone else's history.

### 14. What is the difference between git reset, git revert and git restore?
**Answer:** `git revert` creates a new commit that undoes the changes of an earlier commit, so it is safe for shared branches because history is not rewritten. `git reset` moves the current branch pointer to another commit: `--soft` keeps the changes staged, `--mixed` (the default) keeps them unstaged, and `--hard` throws them away. `git restore` works on files: it discards changes in the working tree or unstages files with `--staged`. Use revert on pushed commits and reset only on local, unpushed work.
**Example:**
```bash
git revert a1b2c3d              # undo a pushed commit safely
git reset --soft HEAD~1         # undo the last local commit, keep changes staged
git restore --staged app.py     # unstage a file
git restore app.py              # discard local edits to a file
```
**Common mistake:** Using `git reset --hard` without realizing uncommitted changes are lost; committed work can often be recovered with `git reflog`.

### 15. What branching strategies do you know, such as trunk-based development and GitFlow?
**Answer:** In trunk-based development, everyone works on short-lived branches (hours to a couple of days) and merges into main often, using feature flags to hide unfinished work. It fits well with CI/CD and frequent deploys. GitFlow uses long-lived develop and main branches plus feature, release and hotfix branches, which suits software with planned, versioned releases but adds overhead and merge pain. GitHub Flow is a simple middle ground: branch from main, open a pull request, review, merge and deploy.
**Example:**
```bash
git switch -c feat/login-rate-limit
# ...small change, commit...
git push -u origin feat/login-rate-limit
# open PR -> CI passes -> review -> squash merge into main -> deploy
```
**Common mistake:** Keeping feature branches open for weeks, which leads to big, painful merges and late integration bugs.

## Linux

### 16. How do Linux file permissions work?
**Answer:** Every file has an owner, a group and permissions for three classes: user (owner), group and others. Each class can have read (r=4), write (w=2) and execute (x=1), so 755 means rwx for the owner and r-x for group and others. For directories, x means you can enter the directory and r means you can list it. `chmod` changes permissions, `chown` changes the owner and group, and special bits such as setuid, setgid and the sticky bit (used on /tmp) add extra behavior.
**Example:**
```bash
ls -l deploy.sh            # -rw-r--r-- 1 app app 512 ... deploy.sh
chmod 755 deploy.sh        # rwxr-xr-x
chmod u+x deploy.sh        # add execute for the owner only
chown app:app /srv/app -R
chmod 600 ~/.ssh/id_ed25519  # private keys must be readable only by the owner
```
**Common mistake:** Fixing a permission error with `chmod 777`, which lets anyone modify or run the file.

### 17. How do processes and signals work? What is the difference between SIGTERM and SIGKILL?
**Answer:** A process is a running program with a PID, and you can inspect processes with `ps`, `top` or `htop`. Signals are messages sent to processes. SIGTERM (15) politely asks a process to stop, so it can finish requests, close connections and clean up; it is the default for `kill`. SIGKILL (9) is handled by the kernel and stops the process immediately; it cannot be caught or ignored, so no cleanup happens. Docker and Kubernetes send SIGTERM first and SIGKILL only after a grace period, so apps should handle SIGTERM for graceful shutdown.
**Example:**
```bash
ps aux | grep gunicorn
kill 1234          # sends SIGTERM
kill -9 1234       # sends SIGKILL (last resort)
kill -HUP 1234     # many daemons reload config on SIGHUP
```
**Common mistake:** Using `kill -9` as the first step, which skips cleanup and can leave corrupted files or lost in-flight work.

### 18. A Linux server is slow. How do you investigate?
**Answer:** Start with the big picture: `uptime` for load averages, then `top` or `htop` to see which processes use CPU and memory. Check memory and swapping with `free -h` and `vmstat 1`, and disk space with `df -h` (and `df -i` for inodes). Use `iostat -x 1` to see if the disk is the bottleneck and `ss -tulpn` to check network sockets and listening ports. Then read the logs with `journalctl -u <service>` or files in `/var/log`, and use `dmesg` to spot kernel events such as the OOM killer stopping a process.
**Example:**
```bash
uptime
top
free -h
df -h
iostat -x 1 5
journalctl -u myapp --since "1 hour ago"
dmesg -T | grep -i "out of memory"
```
**Common mistake:** Restarting the server straight away, which may fix it briefly but destroys the evidence of the real cause.

## Cloud (AWS)

### 19. What are EC2 and S3, and when do you use each?
**Answer:** EC2 (Elastic Compute Cloud) gives you virtual servers where you choose the instance type, operating system and networking, and you are responsible for patching and scaling them. S3 (Simple Storage Service) is object storage for files of any size, such as images, backups, logs and static website files, accessed over an API rather than mounted like a normal disk. S3 is very durable (designed for 11 nines) and has storage classes like Standard, Infrequent Access and Glacier for cheaper long-term data. A typical app runs code on EC2 (or containers or Lambda) and stores user uploads in S3, with EBS volumes as block storage for the EC2 instance.
**Example:**
```bash
aws ec2 describe-instances --filters Name=instance-state-name,Values=running
aws s3 cp backup.tar.gz s3://my-app-backups/2026/12/
aws s3 ls s3://my-app-backups/2026/
```
**Common mistake:** Storing user uploads on the EC2 instance's local disk, so they are lost or not shared when instances are replaced or scaled out.

### 20. What is IAM, and what is the difference between an IAM user and an IAM role?
**Answer:** IAM (Identity and Access Management) controls who can do what in an AWS account, using JSON policies that allow or deny actions on resources. An IAM user is a long-term identity for a person or system with permanent credentials such as a password or access keys. An IAM role has no long-term credentials; trusted entities assume it and receive temporary credentials, which is the right way for EC2 instances, Lambda functions, CI pipelines and other accounts to get access. Follow least privilege, enable MFA, and avoid using the root account for daily work.
**Example:**
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": ["s3:GetObject", "s3:PutObject"],
    "Resource": "arn:aws:s3:::my-app-uploads/*"
  }]
}
```
**Common mistake:** Putting access keys into application code or config files on EC2 instead of attaching an IAM role to the instance.

### 21. What is a VPC? Explain public and private subnets and security groups.
**Answer:** A VPC (Virtual Private Cloud) is your own isolated network in AWS with an IP range you choose. A public subnet has a route to an Internet Gateway, so resources with public IPs there can be reached from the internet; it usually holds load balancers and bastion hosts. A private subnet has no direct route from the internet and usually holds application servers and databases, which reach out through a NAT Gateway. Security groups are stateful firewalls attached to resources and support only allow rules, while network ACLs are stateless rules at the subnet level that support both allow and deny.
**Example:**
```text
VPC 10.0.0.0/16
  public  subnet 10.0.1.0/24  -> route 0.0.0.0/0 to Internet Gateway  (ALB)
  private subnet 10.0.2.0/24  -> route 0.0.0.0/0 to NAT Gateway       (app servers)
  private subnet 10.0.3.0/24  -> no internet route                    (RDS database)
Security group "db": allow TCP 5432 only from security group "app"
```
**Common mistake:** Putting the database in a public subnet or opening its port to 0.0.0.0/0.

## Monitoring and Logging

### 22. What are logs, metrics and traces, and how are they different?
**Answer:** These are the three main pillars of observability. Logs are timestamped records of individual events, such as an error with a stack trace, and are best for detailed debugging. Metrics are numbers measured over time, such as request rate, error rate or CPU usage; they are cheap to store and are used for dashboards and alerts. Traces follow a single request across several services, showing each step (span) and how long it took, which helps find where latency comes from in microservices. OpenTelemetry is the common open standard for collecting all three.
**Example:**
```text
Log:    {"level":"error","msg":"payment failed","order_id":"o-981","trace_id":"4bf9..."}
Metric: http_requests_total{route="/pay",status="500"} 37
Trace:  POST /checkout 820ms -> auth 20ms -> inventory 90ms -> payment-api 680ms
```
**Common mistake:** Relying only on logs and trying to build alerts by searching log text instead of using metrics.

### 23. What should you monitor and alert on for a web service?
**Answer:** A good starting point is the four golden signals: latency, traffic, errors and saturation (how full resources like CPU, memory or connection pools are). Alert on symptoms that users feel, such as a high error rate or slow p99 latency, rather than on every internal cause like brief CPU spikes. Tie alerts to SLOs (for example 99.9% of requests succeed), make every alert actionable, and link it to a runbook. Lower-priority signals can go to dashboards or tickets instead of paging someone at night.
**Example:**
```yaml
# Prometheus alerting rule
groups:
  - name: web
    rules:
      - alert: HighErrorRate
        expr: sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) > 0.05
        for: 10m
        labels: { severity: page }
        annotations:
          summary: "More than 5% of requests are failing"
```
**Common mistake:** Creating so many noisy alerts that the team gets alert fatigue and ignores the important ones.

### 24. What is structured logging and why use correlation IDs?
**Answer:** Structured logging writes logs as key-value data, usually JSON, instead of free text, so log tools can filter and aggregate by fields like user_id, status or latency. A correlation ID (or request ID, or trace ID) is a unique value created when a request enters the system and passed along to every service it calls, usually in an HTTP header. Each log line includes this ID, so you can find every log entry for one request across many services. Also use clear log levels and never log secrets, passwords or full card numbers.
**Example:**
```python
import logging, json, uuid

request_id = headers.get("X-Request-ID") or str(uuid.uuid4())
logging.info(json.dumps({
    "msg": "order created",
    "request_id": request_id,
    "order_id": order.id,
    "duration_ms": 42,
}))
```
**Common mistake:** Logging sensitive data such as tokens or passwords, which turns the log system into a security risk.

## Nginx

### 25. What is a reverse proxy, and how is it different from a forward proxy?
**Answer:** A forward proxy sits in front of clients and sends their requests out to the internet, for example a company proxy that filters web access. A reverse proxy sits in front of servers and receives requests from clients on their behalf, so clients never talk to the backend directly. Nginx is often used as a reverse proxy for TLS termination, load balancing, serving static files, caching, compression, and adding security headers or rate limits. The backend needs headers like X-Forwarded-For and X-Forwarded-Proto to know the real client IP and scheme.
**Example:**
```nginx
server {
    listen 443 ssl;
    server_name app.example.com;
    ssl_certificate     /etc/ssl/app.crt;
    ssl_certificate_key /etc/ssl/app.key;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```
**Common mistake:** Forgetting the forwarding headers, so the app logs only the proxy's IP and builds wrong http links.

### 26. How do you use Nginx as a load balancer?
**Answer:** You define an `upstream` block with a list of backend servers and point `proxy_pass` at it. The default method is round robin; you can also use `least_conn` to send requests to the server with the fewest active connections, `ip_hash` for simple session stickiness, or weights to send more traffic to stronger servers. Open-source Nginx uses passive health checks: with `max_fails` and `fail_timeout`, a server that keeps failing is skipped for a while. Active health checks are a feature of the commercial NGINX Plus.
**Example:**
```nginx
upstream app_backend {
    least_conn;
    server 10.0.2.11:8000 max_fails=3 fail_timeout=30s;
    server 10.0.2.12:8000 max_fails=3 fail_timeout=30s;
    server 10.0.2.13:8000 backup;
}

server {
    listen 80;
    location / {
        proxy_pass http://app_backend;
    }
}
```
**Common mistake:** Storing user sessions in each app server's memory, so users get logged out when the load balancer sends them to another server.

### 27. What do 502 and 504 errors from Nginx mean, and how do you debug them?
**Answer:** A 502 Bad Gateway means Nginx could not get a valid response from the backend, for example because the app is down, crashed, is listening on a different port or socket, or closed the connection. A 504 Gateway Timeout means the backend was reachable but did not answer in time, usually because of slow queries, overloaded workers or a timeout that is too short. To debug, check the Nginx error log, confirm the backend process is running and listening, and read the application logs. For 504s, find out why the request is slow before you simply raise `proxy_read_timeout`.
**Example:**
```bash
tail -f /var/log/nginx/error.log      # e.g. "connect() failed (111: Connection refused)"
systemctl status myapp
ss -ltnp | grep 8000                  # is anything listening on the upstream port?
curl -v http://127.0.0.1:8000/healthz
nginx -t && systemctl reload nginx    # test config, then reload without downtime
```
**Common mistake:** Fixing every 504 by raising timeouts, which hides slow endpoints instead of fixing them.

## Production Readiness

### 28. How do you achieve zero-downtime deployments?
**Answer:** Run at least two instances behind a load balancer and replace them gradually with a rolling, blue-green or canary deployment. New instances receive traffic only after their readiness check passes, and old instances are drained: they stop getting new requests, finish in-flight ones, and shut down gracefully on SIGTERM. Database changes must be backward compatible using the expand-and-contract pattern, so old and new code can run at the same time. Finally, watch metrics during the rollout and roll back automatically or quickly if errors rise.
**Example:**
```yaml
# Kubernetes Deployment strategy
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 0
    maxSurge: 1
# plus a readinessProbe and terminationGracePeriodSeconds: 30
```
**Common mistake:** Running a destructive migration, such as dropping or renaming a column, in the same release that changes the code.

### 29. What makes a good health check endpoint?
**Answer:** A health check endpoint lets load balancers and orchestrators know whether an instance should get traffic or be restarted. A liveness-style check should be fast and only confirm that the process works, without calling other services. A readiness-style check can verify that the app is ready to serve, for example that it has warmed up and can reach its database, and should return a non-200 status when it is not. Keep health checks lightweight, do not require authentication from the load balancer, and avoid exposing sensitive details in the response.
**Example:**
```python
@app.get("/healthz")
def liveness():
    return {"status": "ok"}

@app.get("/ready")
def readiness():
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        raise HTTPException(status_code=503, detail="database unavailable")
```
**Common mistake:** Having a health endpoint that always returns 200, even when the app cannot reach its database or serve real requests.

### 30. How do you plan for rollback when a release goes wrong?
**Answer:** Make rollback a fast, practiced, mostly automated step instead of an emergency fix. Keep versioned, immutable artifacts (such as Docker images tagged by version or commit SHA) so you can redeploy the previous version in minutes. Keep database migrations backward compatible so the old code still works with the new schema, because database changes are the hardest part to undo. Use feature flags to turn off a broken feature without redeploying, and define clear signals, such as error rate or latency SLOs, that trigger a rollback.
**Example:**
```bash
# Kubernetes
kubectl rollout history deployment/web
kubectl rollout undo deployment/web
kubectl rollout status deployment/web

# Or redeploy a known-good image tag
kubectl set image deployment/web web=myorg/web:1.4.1
```
**Common mistake:** Deploying with the `latest` tag, so there is no clear previous version to roll back to.
