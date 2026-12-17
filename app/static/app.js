let csrfToken = "", registration = false, editing = null, buildingNames = {}, campusZone = "America/New_York";
const $ = id => document.getElementById(id);
const emailVerification = document.body.dataset.emailVerification === "on";
const days = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"];
async function request(path, method="GET", data) {
  const controller = new AbortController();
  const timer = setTimeout(()=>controller.abort(), 12000);
  try {
    let response;
    try {
      response = await fetch(path,{method,signal:controller.signal,headers:{"Content-Type":"application/json","X-CSRF-Token":csrfToken},body:data===undefined?undefined:JSON.stringify(data)});
    } catch(error) {
      throw new Error(error.name==="AbortError"
        ? "The request timed out. Refresh to check whether your change was saved before trying again."
        : "Cannot reach the server. Check your connection, then refresh to check whether your change was saved.");
    }
    if(response.status===204) return null;
    let result;
    try {result=await response.json();} catch(error) {
      throw new Error("The server returned an unreadable response. Refresh to check your data before trying again.");
    }
    if(!response.ok) {
      const error = new Error(result?.error?.message || "Request failed. Please try again.");
      error.status=response.status;
      throw error;
    }
    return result;
  } finally {clearTimeout(timer);}
}
function element(tag,text){const e=document.createElement(tag);e.textContent=text;return e;}
function message(text){$("message").textContent=text;}
function report(error){message(error.message);}
function dateTime(value){return new Date(value).toLocaleString("en-US",{timeZone:campusZone,weekday:"short",month:"short",day:"numeric",hour:"numeric",minute:"2-digit",timeZoneName:"short"});}
async function submit(form, action, onError=report){
  const buttons=form.querySelectorAll('button');
  buttons.forEach(button=>button.disabled=true);
  try {await action();} catch(error){onError(error);} finally {buttons.forEach(button=>button.disabled=false);}
}
const verificationForm=$("verify-form");
let pendingVerification=null, profileEmail="";
function openVerification({screen,email,title,label,path,method,data,complete}) {
  pendingVerification={screen,path,method,data,complete};
  $(screen).hidden=true;
  $("account-menu").hidden=true;
  $("verify-title").textContent=title;
  $("verify-address").textContent=email;
  const deleting=method==="DELETE";
  $("verify-consequence").hidden=!deleting;
  $("verify-submit").textContent=label;
  $("verify-submit").classList.toggle("danger",deleting);
  $("verify-back").textContent=deleting?"Cancel deletion":"Back";
  $("verify-status").textContent="";
  verificationForm.reset();
  $("verify-email").hidden=false;
  $("verify-code").focus();
}
function closeVerification() {
  const {screen}=pendingVerification;
  pendingVerification=null;
  verificationForm.reset();
  $("verify-email").hidden=true;
  $(screen).hidden=false;
  $("account-menu").hidden=screen==="login-panel";
}
async function verifyAction(resend) {
  const {path,method,data,complete}=pendingVerification;
  $("verify-status").textContent="";
  await submit(verificationForm,async()=>{
    const payload=resend?data:{...data,code:$("verify-code").value};
    const result=await request(path,method,payload);
    if(resend){
      verificationForm.reset();
      $("verify-status").textContent="A new code was sent.";
      $("verify-code").focus();
      return;
    }
    await complete(result);
  },error=>{$("verify-status").textContent=error.message;});
}
verificationForm.onsubmit=event=>{event.preventDefault();verifyAction(false);};
$("verify-resend").onclick=()=>verifyAction(true);
$("verify-back").onclick=()=>{
  const {screen,method}=pendingVerification;
  closeVerification();
  if(screen==="login-panel")$("login").elements.email.focus();
  else if(method==="DELETE")$("delete-account").elements.password.focus();
  else $("password-form").elements.current_password.focus();
};
function resetClassForm(){editing=null;$("class-form").reset();$("class-form-title").textContent="Add a class";$("class-save").textContent="Add class";$("cancel-edit").hidden=true;}
async function refreshStudent(){
  const [data,classes] = await Promise.all([request("/api/recommendations"),request("/api/classes")]);
  campusZone=data.campus_timezone;$("campus-time").textContent="Campus time zone: "+campusZone;
  setRecommendedMapLot(data.recommendation?.lot_id ?? null);
  const box=$("recommendation");box.replaceChildren();
  const reasons={no_upcoming_class:"Add a class to get your parking recommendation.",permit_required:"Save your permit below to find eligible parking.",no_eligible_lot:"No suitable lot is available right now. Refresh later or contact campus parking.",outdated_availability:"There are no usable recent counts for your eligible lots. Check the map for report times and confirm availability before traveling."};
  if(!data.recommendation){
    box.append(element("h3","Your next parking plan"),element("p",reasons[data.reason]||"No recommendation available."));
    if(data.reason==="no_upcoming_class"){
      const scheduleButton=element("button","Open class schedule");
      scheduleButton.type="button";
      scheduleButton.onclick=()=>showAccountView("schedule");
      box.append(scheduleButton);
    }
  }
  else {
    const r=data.recommendation, tag=element("span","RECOMMENDED FOR YOUR NEXT CLASS");tag.className="tag";
    box.append(tag,element("h3",r.name));const metrics=element("p",r.available_spaces+" reported spaces | "+r.walking_minutes+"-minute walk");metrics.className="metrics";box.append(metrics);
    box.append(element("p",data.class_info.title+" | "+data.class_info.building_name+" | "+dateTime(data.class_info.starts_at)),element("p","Be parked by "+dateTime(r.parked_by)),element("p","Accepted permits: "+r.accepted_permits.join(", ")),element("p","Space count reported "+dateTime(r.updated_at)));
    box.append(element("p","Park-by time = class start minus a "+r.walking_minutes+"-minute estimated walk and a "+r.arrival_buffer_minutes+"-minute arrival buffer."));
    if(data.provisional){const p=element("p","Future class: this plan is provisional. Current counts do not predict future availability; refresh before traveling.");p.className="warning";box.append(p);}
    if(r.late_arrival_warning)box.append(element("p","The suggested parking time has passed. Allow extra time."));
    if(data.alternatives.length)box.append(element("p","Other options: "+data.alternatives.map(a=>a.name+" ("+a.walking_minutes+" min, "+a.available_spaces+" spaces)").join("; ")));
  }
  const list=$("classes");list.replaceChildren();
  if(!classes.length)list.append(element("p","Your schedule is empty. Add your first class above."));
  for(const c of classes.sort((a,b)=>a.weekday-b.weekday||a.start_time.localeCompare(b.start_time))){
    const item=element("article","");item.className="schedule-item";
    const row=element("div","");row.className="row";const text=element("div","");text.append(element("strong",c.title),element("p",days[c.weekday]+" | "+c.start_time.slice(0,5)+"-"+c.end_time.slice(0,5)+" | "+buildingNames[c.building_id]));
    const actions=element("div","");actions.className="actions";const edit=element("button","Edit"),del=element("button","Delete");edit.className=del.className="secondary";
    edit.onclick=()=>{editing=c.class_id;for(const k of ["title","weekday","building_id","start_time","end_time"])$("class-form").elements[k].value=k.includes("time")?c[k].slice(0,5):c[k];$("class-form-title").textContent="Edit class";$("class-save").textContent="Save changes";$("cancel-edit").hidden=false;$("class-form").elements.title.focus();};
    del.onclick=async()=>{if(!confirm("Delete "+c.title+" from your schedule?"))return;del.disabled=true;try{await request("/api/classes/"+c.class_id,"DELETE");if(editing===c.class_id)resetClassForm();message("Class deleted.");await refreshStudent();}catch(e){report(e);del.disabled=false;}};
    actions.append(edit,del);row.append(text,actions);item.append(row);list.append(item);
  }
}
async function refreshAdmin(){
  const lots=await request("/api/admin/lots");
  const panel=$("lots");panel.replaceChildren();
  for(const lot of lots){
    const form=element("form","");form.className="card";form.setAttribute("aria-label",lot.name);form.append(element("h3",lot.name));
    const label=element("label","Reported spaces / "+lot.capacity);const count=element("input","");count.type="number";count.min=0;count.max=lot.capacity;count.value=lot.available_spaces;count.required=true;label.append(count);form.append(label);
    const statusLabel=element("label","Lot status"),select=element("select","");
    select.setAttribute("aria-label","Lot status");
    for(const state of ["open","closed"]){const option=element("option",state);option.value=state;select.append(option);}select.value=lot.status;statusLabel.append(select);form.append(statusLabel);
    count.oninput=()=>{if(count.valueAsNumber===0)select.value="closed";};
    select.onchange=()=>{if(select.value==="closed")count.value=0;else if(count.valueAsNumber===0)count.focus();};
    form.append(element("button","Save lot"));const timestamp=element("p",mapReportTime(lot));timestamp.className="note";form.append(timestamp);
    const confirmLabel=element("label","");confirmLabel.className="confirm-count";
    const confirmed=element("input","");confirmed.type="checkbox";
    confirmLabel.append(confirmed,element("span","Confirm this count is still accurate"));form.append(confirmLabel);
    form.onsubmit=e=>{e.preventDefault();submit(form,async()=>{const changes={status:select.value};if(confirmed.checked||Number(count.value)!==lot.available_spaces)changes.available_spaces=Number(count.value);await request("/api/admin/lots/"+lot.lot_id,"PATCH",changes);message(lot.name+" saved. Student recommendations now use this update.");await refreshAdmin();});};
    panel.append(form);
  }
}
async function show(){
  const user=await request("/api/me");
  $("login-panel").hidden=true;
  $("campus-label").hidden=true;
  $("account-menu").hidden=false;
  $("dashboard").hidden=false;
  $("welcome").textContent=user.role==="admin"?"Parking administration":"Your parking plan";
  $("profile-form").elements.display_name.value=user.display_name;
  profileEmail=user.email;
  $("profile-email").textContent="Sign-in email: "+user.email;
  $("account").textContent=user.display_name ? user.display_name+" | "+user.email : user.email;
  $("student").hidden=user.role!=="student";$("admin").hidden=user.role!=="admin";
  $("student-permit").hidden=user.role!=="student";
  $("student-account-data").hidden=user.role!=="student";
  $("go-schedule").hidden=user.role!=="student";
  $("go-history").hidden=user.role!=="admin";
  startCampusMap();
  if(user.role==="admin"){await refreshAdmin();return;}
  const [permits,buildings]=await Promise.all([request("/api/permits"),request("/api/buildings")]);
  $("permit").replaceChildren();const blank=element("option","Choose your permit");blank.value="";$("permit").append(blank);
  for(const p of permits){const option=element("option",p.name);option.value=p.permit_id;$("permit").append(option);}$("permit").value=user.permit_id||"";
  $("building").replaceChildren();for(const b of buildings){buildingNames[b.building_id]=b.name;const option=element("option",b.name);option.value=b.building_id;$("building").append(option);}
  await refreshStudent();
}
$("auth-switch").onclick=()=>{
  registration=!registration;
  $("auth-title").textContent=registration?"Create your account":"Welcome back";
  $("auth-help").textContent=registration
    ? (emailVerification?"Use a real email address you can access and a password of at least 12 characters.":"Use at least 12 characters for your password.")
    : "Sign in to see your schedule and parking options.";
  $("auth-submit").textContent=registration?(emailVerification?"Send verification code":"Create account"):"Sign in";
  $("auth-switch").textContent=registration?"Already have an account? Sign in":"Create a student account";
  $("login").elements.password.minLength=registration?12:1;
  $("login").elements.password.autocomplete=registration?"new-password":"current-password";
  $("auth-message").textContent="";
  message("");
};
async function signIn(data, created) {
  const user=await request("/api/auth/login","POST",data);
  csrfToken=user.csrf_token;
  $("login").reset();
  message(created?"Account created. Save your permit and add your first class.":"");
  await show();
}
async function authenticate(){
  const form=$("login");
  if(!form.reportValidity())return;
  $("auth-message").textContent="";
  $("auth-switch").disabled=true;
  try {
    await submit(form,async()=>{
      const {email,password}=form.elements;
      const data={email:email.value,password:password.value};
      if(registration){
        const path="/api/auth/register";
        const result=await request(path,"POST",data);
        if(result.verification_required){
          openVerification({
            screen:"login-panel",email:data.email,title:"Verify your email",
            label:"Verify and create account",path,method:"POST",data,
            complete:async()=>{
              closeVerification();
              try {await signIn(data,true);}
              catch(error){$("auth-message").textContent="Account created. Sign in to continue. "+error.message;}
            },
          });
          return;
        }
      }
      await signIn(data,registration);
    },error=>{$("auth-message").textContent=error.message;});
  } finally {$("auth-switch").disabled=false;}
}
$("login").onsubmit=e=>{e.preventDefault();authenticate();};
$("permit-form").onsubmit=e=>{e.preventDefault();submit(e.target,async()=>{await request("/api/me/permit","PATCH",{permit_id:Number($("permit").value)});message("Permit saved.");await refreshStudent();});};
$("class-form").onsubmit=e=>{e.preventDefault();submit(e.target,async()=>{const data=Object.fromEntries(new FormData(e.target));data.weekday=Number(data.weekday);data.building_id=Number(data.building_id);await request(editing?"/api/classes/"+editing:"/api/classes",editing?"PATCH":"POST",data);resetClassForm();message("Class saved to your weekly schedule.");await refreshStudent();});};
$("cancel-edit").onclick=resetClassForm;
const accountMenu=$("account-menu");
const accountViews={
  dashboard:["dashboard-home","welcome"],
  profile:["profile-panel","profile-heading"],
  schedule:["schedule-panel","schedule-heading"],
  history:["history-panel","history-heading"],
};
function showAccountView(view){
  if($("go-"+view).hidden)return;
  const returning=$("dashboard-home").hidden && view==="dashboard";
  accountMenu.open=false;
  if(view!=="profile"){
    $("password-form").reset();
    $("delete-account").reset();
    $("password-message").textContent="";
    $("delete-message").textContent="";
  }
  for(const [name,[panel]] of Object.entries(accountViews)){
    $(panel).hidden=name!==view;
    if(name===view)$("go-"+name).setAttribute("aria-current","page");
    else $("go-"+name).removeAttribute("aria-current");
  }
  $(accountViews[view][1]).focus();
  if(returning)refreshCampusMap();
  if(view==="history")refreshHistory();
}
for(const view of Object.keys(accountViews)){
  $("go-"+view).onclick=()=>showAccountView(view);
}
document.addEventListener("click",event=>{
  if(accountMenu.open&&!accountMenu.contains(event.target))accountMenu.open=false;
});
accountMenu.addEventListener("keydown",event=>{
  if(event.key==="Escape"&&accountMenu.open){
    event.preventDefault();
    accountMenu.open=false;
    accountMenu.querySelector("summary").focus();
  }
});
$("profile-form").onsubmit=e=>{
  e.preventDefault();$("profile-message").textContent="";
  submit(e.target,async()=>{
    try {
      const saved=await request("/api/me","PATCH",{display_name:e.target.elements.display_name.value});
      e.target.elements.display_name.value=saved.display_name;
      $("account").textContent=saved.display_name ? saved.display_name+" | "+profileEmail : profileEmail;
      $("profile-message").textContent="Profile saved.";
    } catch(error){$("profile-message").textContent=error.message;}
  });
};
function finishPasswordChange(result) {
  $("password-form").reset();
  // Reload discards cached private views and obtains a fresh anonymous CSRF token.
  sessionStorage.setItem("parking-password-changed",result.message);
  location.reload();
}
function updatePassword(){
  const form=$("password-form");
  if(!form.reportValidity())return;
  $("password-message").textContent="";
  submit(form,async()=>{
    const fields=form.elements;
    if(fields.new_password.value!==fields.confirm_password.value){$("password-message").textContent="New passwords do not match.";return;}
    try {
      const data={current_password:fields.current_password.value,new_password:fields.new_password.value};
      const path="/api/me/password";
      const result=await request(path,"POST",data);
      if(result.verification_required){
        openVerification({
          screen:"dashboard",email:profileEmail,title:"Verify your password change",
          label:"Verify and change password",path,method:"POST",data,complete:finishPasswordChange,
        });
        return;
      }
      finishPasswordChange(result);
    } catch(error){$("password-message").textContent=error.message;}
    finally{if(!emailVerification)form.reset();}
  });
}
$("password-form").onsubmit=e=>{e.preventDefault();updatePassword();};
if(sessionStorage.getItem("parking-password-changed")){
  message(sessionStorage.getItem("parking-password-changed"));sessionStorage.removeItem("parking-password-changed");
}
$("refresh").onclick=()=>refreshStudent().catch(report);
$("logout").onclick=async()=>{try{await request("/api/auth/logout","POST",{});location.reload();}catch(error){report(error);}};
(async()=>{try{csrfToken=(await request("/api/auth/csrf")).csrf_token;await show();}catch(error){if(error.status!==401)report(error);}})();

$("delete-account").onsubmit = e => {
  e.preventDefault();
  if (!emailVerification && !confirm("Permanently delete your account, permit choice and all saved classes? This cannot be undone.")) return;
  $("delete-message").textContent="";
  submit(e.target, async () => {
    const path="/api/me", method="DELETE";
    const data={password:e.target.elements.password.value};
    const result=await request(path,method,data);
    if(result?.verification_required){
      openVerification({
        screen:"dashboard",email:profileEmail,title:"Verify account deletion",
        label:"Verify and delete account",path,method,data,complete:()=>location.reload(),
      });
      return;
    }
    location.reload();
  },error=>{$("delete-message").textContent=error.message;});
};
async function refreshHistory(){
  const button=$("refresh-history");
  if(button.disabled)return;
  button.disabled=true;
  $("history-status").textContent="";
  try {
    const rows = await request("/api/admin/history");
    const box = $("audit-history"); box.replaceChildren();
    if (!rows.length) box.append(element("p", "No administrator changes recorded."));
    for (const row of rows) box.append(element("p", dateTime(row.changed_at) + " | Lot " + row.lot_id + " | Administrator " + row.actor_id + " | " + JSON.stringify(row.changes)));
  } catch (error) {
    $("history-status").textContent=error.message;
  } finally {
    button.disabled=false;
  }
}
$("refresh-history").onclick=refreshHistory;
