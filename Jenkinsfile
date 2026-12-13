pipeline {
    agent any
    options { timestamps(); disableConcurrentBuilds(); skipDefaultCheckout(true) }
    environment { NEXUS_URL = 'http://nexus:8081/repository/maven-releases' }
    stages {
        stage('Checkout') { steps { checkout scm } }
        stage('Test') { steps { sh 'mvn -B -ntp test' } }
        stage('Package JAR') {
            steps {
                sh 'mvn -B -ntp -Drevision=1.0.${BUILD_NUMBER} -DskipTests package'
                archiveArtifacts artifacts: 'target/*.jar', fingerprint: true
            }
        }
        stage('Publish to Nexus') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'nexus-credentials', usernameVariable: 'NEXUS_USER', passwordVariable: 'NEXUS_PASS')]) {
                    sh '''
set +x
version="1.0.${BUILD_NUMBER}"
url="$NEXUS_URL/com/fernand/final-webapp/$version/final-webapp-$version.jar"
curl --fail --silent --show-error --user "$NEXUS_USER:$NEXUS_PASS" --upload-file "target/final-webapp-$version.jar" "$url"
curl --fail --silent --show-error --user "$NEXUS_USER:$NEXUS_PASS" "$url" -o target/nexus-verification.jar
sha256sum "target/final-webapp-$version.jar" target/nexus-verification.jar
cmp "target/final-webapp-$version.jar" target/nexus-verification.jar
printf 'Verified Nexus artifact: %s\n' "$url"
'''
                }
            }
        }
    }
    post { always { junit 'target/surefire-reports/*.xml' } }
}
