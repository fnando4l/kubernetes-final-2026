import jenkins.model.Jenkins
import hudson.security.*
import com.cloudbees.plugins.credentials.*
import com.cloudbees.plugins.credentials.domains.Domain
import com.cloudbees.plugins.credentials.impl.UsernamePasswordCredentialsImpl
import org.jenkinsci.plugins.workflow.job.WorkflowJob
import org.jenkinsci.plugins.workflow.cps.CpsScmFlowDefinition
import hudson.plugins.git.*

def j=Jenkins.get()
def realm=new HudsonPrivateSecurityRealm(false)
realm.createAccount('fernand',System.getenv('JENKINS_ADMIN_PASSWORD'))
j.setSecurityRealm(realm)
def auth=new FullControlOnceLoggedInAuthorizationStrategy()
auth.setAllowAnonymousRead(false)
j.setAuthorizationStrategy(auth)
j.setNumExecutors(1)
def store=SystemCredentialsProvider.getInstance().getStore()
def old=store.getCredentials(Domain.global()).find { it.id=='nexus-credentials' }
if(old) store.removeCredentials(Domain.global(),old)
store.addCredentials(Domain.global(),new UsernamePasswordCredentialsImpl(CredentialsScope.GLOBAL,'nexus-credentials','Local final project Nexus publisher','admin',System.getenv('NEXUS_ADMIN_PASSWORD')))
def job=j.getItem('kubernetes-final')
if(job==null) job=j.createProject(WorkflowJob,'kubernetes-final')
job.setDefinition(new CpsScmFlowDefinition(new GitSCM([new UserRemoteConfig(System.getenv('PROJECT_REPO'),null,null,null)],[new BranchSpec('*/main')],false,[],null,null,[]),'Jenkinsfile'))
job.save()
j.save()
