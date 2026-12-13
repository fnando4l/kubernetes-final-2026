FROM maven:3.9.11-eclipse-temurin-21 AS maven
FROM jenkins/jenkins:lts-jdk21
USER root
COPY --from=maven /usr/share/maven /opt/maven
RUN ln -s /opt/maven/bin/mvn /usr/local/bin/mvn
USER jenkins
RUN jenkins-plugin-cli --plugins workflow-aggregator git credentials-binding pipeline-stage-view timestamper junit
COPY jenkins/init.groovy /usr/share/jenkins/ref/init.groovy.d/01-final.groovy
