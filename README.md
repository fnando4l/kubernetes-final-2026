# Kubernetes Final Project

Fernand Gbodjo · Software Development Practices · Fall 2026

Public source: https://github.com/fnando4l/kubernetes-final-2026

This project runs Jenkins, Nexus Repository, MySQL, and a Spring Boot application in the `final-project` namespace of Minikube. Jenkins checks out this repository, runs the database-backed application tests, packages an executable JAR, uploads it to Nexus, downloads it again, and compares its bytes. The application Pod retrieves that exact versioned JAR from Nexus and runs it on Java 21. Its API writes to the MySQL Pod through the `mysql` Service.

The webapp uses a JRE image and an init container that downloads the published JAR. No custom application image or Docker registry is needed for the required JAR publishing workflow. Jenkins itself uses the included custom image, built from the official Jenkins LTS and Maven images.

## Requirements

Install Docker (Docker Desktop or Colima), Minikube, Python 3, Git, and Bash. The script uses Minikube's matching kubectl client. Reserve about 8 GB of memory for the Docker runtime and enough disk space for the container images and Nexus data. This is a single-node local demonstration. Its small Nexus memory allocation is intended only for this workload.

On macOS with Colima, an example isolated runtime is:

```sh
colima start final2026 --cpu 4 --memory 8 --disk 24 --root-disk 8 --mount none --ssh-config=false --activate=false
export DOCKER_HOST=unix://$HOME/.colima/final2026/docker.sock
```

## Automatic deployment

```sh
git clone https://github.com/fnando4l/kubernetes-final-2026.git
cd kubernetes-final-2026
chmod +x deploy.sh access.sh
./deploy.sh
```

`deploy.sh` starts Minikube profile `fg-final`, builds the Jenkins image, applies the manifests, waits for MySQL and Nexus, configures the Jenkins job, runs the pipeline, deploys the published JAR, and checks the app against the real MySQL database. It finally lists every ConfigMap, Deployment, Service, Pod, PV, and PVC. It exits with a nonzero status if a required command, pipeline, rollout, or data check fails.

The deployment keeps runtime credentials in `.runtime/credentials.json` with owner-only permissions and a Kubernetes Secret. Both `.runtime/` and `evidence/` are excluded from Git. The MySQL values in `mysql-configmap.yaml` are deliberately public demonstration credentials to match Task 4. Do not reuse them for real accounts or expose this database publicly.

The first startup downloads container images, Maven dependencies, and Jenkins plugins, so it can take several minutes. For a repeat deployment, set `SKIP_IMAGE_BUILD=1` only when `final-jenkins:1` already exists in the same Minikube profile. Persistent volumes use `Retain`, and rerunning the script preserves existing data and Jenkins credentials.

## Open the running services

```sh
./access.sh
```

Keep that command running while using these local endpoints:

- Jenkins: http://127.0.0.1:18483 (username `fernand`)
- Nexus: http://127.0.0.1:18481 (username `admin`)
- Webapp: http://127.0.0.1:18480/
- Health and database status: http://127.0.0.1:18480/actuator/health
- MySQL-backed API: http://127.0.0.1:18480/api/messages

Use the generated local credential file for the Jenkins and Nexus passwords. The Services are ClusterIP; access is bound to the computer's loopback interface by the port-forwards.

## Apply and verify each required YAML file

For the commands below:

```sh
alias kubectl='minikube -p fg-final kubectl -- --context=fg-final -n final-project'
```

| Task | File and apply command | Verification commands |
| --- | --- | --- |
| 1 | `kubectl apply -f jenkins-deployment.yaml` | `kubectl rollout status deployment/jenkins`; `kubectl get pods -l app=jenkins`; open Jenkins |
| 2 | `kubectl apply -f nexus-deployment.yaml` | `kubectl rollout status deployment/nexus`; `kubectl get pods -l app=nexus`; open Nexus |
| 3 | `kubectl apply -f mysql-deployment.yaml` | `kubectl rollout status deployment/mysql`; `kubectl get pods -l app=mysql`; run the SQL query below |
| 4 | `kubectl apply -f mysql-configmap.yaml` | `kubectl get configmap mysql-config`; `kubectl describe configmap mysql-config` |
| 5 | `Jenkinsfile` is loaded from this repository's `main` branch | Jenkins job `kubernetes-final`; successful Checkout, Test, Package JAR, Publish to Nexus stages; archived JAR; Nexus asset |
| 6 | `kubectl apply -f webapp-deployment.yaml` | `kubectl rollout status deployment/webapp`; `kubectl get pods -l app=webapp`; app and health requests |
| 7 | `kubectl apply -f pv.yaml` | `kubectl get pv`; `kubectl describe pv final-mysql-pv` |
| 8 | `kubectl apply -f pvc.yaml` | `kubectl get pvc`; `kubectl describe pvc mysql-pvc` |
| 9 | `kubectl apply -f service.yaml` | `kubectl get services`; `kubectl get endpointslices`; successful webapp request |
| 10 | `./deploy.sh` | Exit status 0 and the final resource and application checks |

Apply `namespace.yaml`, `pv.yaml`, and `pvc.yaml` before their dependent Deployments. `deploy.sh` creates `final-credentials` before Jenkins and the webapp need it. The checked-in webapp manifest selects artifact version `1.0.1`, the first Jenkins build. On subsequent runs the script renders the actual build version into `.runtime/webapp-applied.yaml` before applying it.

## Verify the app and its database

With `access.sh` running:

```sh
curl -fsS http://127.0.0.1:18480/
curl -fsS http://127.0.0.1:18480/actuator/health
curl -fsS -X POST http://127.0.0.1:18480/api/messages \
  -H 'Content-Type: application/json' \
  -d '{"content":"My final project database check"}'
curl -fsS http://127.0.0.1:18480/api/messages
kubectl exec deployment/mysql -- sh -c \
  'MYSQL_PWD="$MYSQL_PASSWORD" mysql --protocol=TCP -h 127.0.0.1 -u "$MYSQL_USER" "$MYSQL_DATABASE" -e "SELECT id, content FROM messages ORDER BY id;"'
```

Match the ID and content returned by POST and GET to the row from the direct SQL query. The health response reports the real datasource status. The API also supports PUT and DELETE at `/api/messages/{id}`, with input validation and 404 responses for missing rows.

## Tests and artifact location

The JUnit suite tests the greeting and database health, an insert/read/update/delete cycle, blank-input rejection, and missing-row handling. It uses a real H2 datasource in MySQL mode, without mocking the repository. The deployment's live API and direct SQL checks separately verify real MySQL connectivity.

```sh
mvn -B -ntp test
mvn -B -ntp -Drevision=1.0.1 package
```

Use JDK 17 or newer and Maven 3.9 if running Maven outside Jenkins. Jenkins includes Maven 3.9.11 and JDK 21.

Nexus stores each build at:

```text
http://nexus:8081/repository/maven-releases/com/fernand/final-webapp/1.0.BUILD_NUMBER/final-webapp-1.0.BUILD_NUMBER.jar
```

Through `access.sh`, replace `nexus:8081` with `127.0.0.1:18481`. Each build number creates a new version instead of overwriting a previous release.

## Storage and stopping

Three PV/PVC pairs persist MySQL data, Jenkins jobs, and Nexus artifacts under `/data/fernand-final/` inside the Minikube node. This hostPath arrangement is specific to a single-node lab.

To stop the lab without deleting data:

```sh
minikube -p fg-final stop
colima stop final2026
```

Deleting the Minikube profile also deletes its node-local data. Do that only when the project evidence has been saved and the data is no longer needed.

## Sources

- Final requirements: https://kevinli-webbertech.github.io/blog/html/courses/dev_ops/homework/final.html
- Course discussion: https://kevinli-webbertech.github.io/blog/html/courses/dev_ops/homework/final_project_discussion.html
- Spring Boot 3.5.7: https://spring.io/blog/2025/10/23/spring-boot-3-5-7-available-now/
- Official Jenkins Docker guidance: https://www.jenkins.io/doc/book/installing/docker/
- Nexus container guidance: https://help.sonatype.com/en/cloud-deployments.html
