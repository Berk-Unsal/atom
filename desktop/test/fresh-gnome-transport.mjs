// Host-only automation transport. The guest runs its ordinary installed app;
// no Node CLI, injected loader, privileged app probe or RF replacement is used.
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import net from "node:net";
import { spawn, execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { launchNative } from "./native-launch.mjs";
import { nativeChooserFailure } from "./qualification-support.mjs";
import { runNativeChooser } from "./fresh-gnome-chooser-transport.mjs";
import { runNativePrint } from "./fresh-gnome-print-transport.mjs";

import { guestDisplayArguments, ozoneArgument, validateGuestArguments } from "./fresh-gnome-session.mjs";

const quote = (value) => `'${value.replaceAll("'", "'\\''")}'`;
const guestExecutable = "/opt/atom-planner/atom-desktop";

async function configuration(file) {
  assert.equal(process.env.GITHUB_ACTIONS, "true");
  assert.equal(process.env.RUNNER_ENVIRONMENT, "github-hosted");
  assert.equal(process.platform, "linux"); assert.equal(process.arch, "x64");
  assert.ok(process.getuid() >= 1001);
  const control = path.resolve(file), transport = path.dirname(control), workspace = path.dirname(transport);
  assert.equal(transport, await fs.realpath(transport));
  assert.equal(path.dirname(workspace), await fs.realpath(process.env.RUNNER_TEMP));
  assert.ok(path.basename(workspace).startsWith("atom-fresh-gnome-"));
  for (const [target, mode] of [[workspace, 0o700], [transport, 0o700], [control, 0o600]]) {
    const stat = await fs.lstat(target);
    assert.equal(stat.isSymbolicLink(), false); assert.equal(stat.uid, process.getuid()); assert.equal(stat.mode & 0o777, mode);
  }
  const config = JSON.parse(await fs.readFile(control, "utf8"));
  assert.equal(config.uid, process.getuid()); assert.equal(config.user, "atom-ci");
  assert.ok(Number.isInteger(config.port) && config.port > 1024 && config.port < 65536);
  assert.match(config.nonce, /^[a-f0-9]{48}$/);
  const session = config.desktop_environment, allowed = new Set(["DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "GDMSESSION", "DESKTOP_SESSION", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR", "LANG"]);
  assert.ok(session && Object.keys(session).every((key) => allowed.has(key)));
  assert.ok(Object.values(session).every((value) => typeof value === "string" && !value.includes("\0")));
  assert.equal(session.XDG_RUNTIME_DIR, `/run/user/${config.uid}`);
  assert.equal(session.DBUS_SESSION_BUS_ADDRESS, `unix:path=/run/user/${config.uid}/bus`);
  assert.ok(["wayland", "x11"].includes(session.XDG_SESSION_TYPE));
  assert.equal(config.requested_session, session.XDG_SESSION_TYPE);
  const key = path.join(transport, "id_ed25519"), stat = await fs.lstat(key);
  assert.equal(stat.isFile() && !stat.isSymbolicLink(), true); assert.equal(stat.uid, process.getuid()); assert.equal(stat.mode & 0o777, 0o600);
  return { ...config, transport, share: path.join(workspace, "share"), key };
}

function sshArgs(config) {
  return ["-F", "/dev/null", "-p", String(config.port), "-i", config.key,
    "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none", "-o", "BatchMode=yes", "-o", "ConnectTimeout=4",
    "-o", "StrictHostKeyChecking=yes", "-o", "LogLevel=ERROR",
    "-o", `UserKnownHostsFile=${path.join(config.transport, "known_hosts")}`];
}
function remotePython(config, code, payload) {
  return execFileSync("ssh", [...sshArgs(config), `${config.user}@127.0.0.1`, `python3 -c ${quote(code)}`],
    { input: JSON.stringify(payload) + "\n", encoding: "utf8", timeout: 12_000, maxBuffer: 1024 * 1024 });
}

export async function wrapperMain(file, args) {
  const config = await configuration(file), children = new Set(), servers = new Set();
  validateGuestArguments(args, config.requested_session);
  const cwd = await fs.realpath(process.cwd());
  assert.ok(cwd.startsWith(config.share + path.sep));
  const environment = { PATH: "/usr/bin:/bin", ...config.desktop_environment };
  for (const key of ["HOME", "XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME",
    "ATOM_DESKTOP_TEST_PROFILE", "ATOM_DESKTOP_TEST_RESOURCES", "ATOM_DESKTOP_DEV_SERVER"]) {
    if (process.env[key]) environment[key] = process.env[key];
  }
  assert.ok(environment.HOME?.startsWith(config.share + path.sep));
  for (const key of ["XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"]) {
    assert.ok(environment[key]?.startsWith(environment.HOME + path.sep));
  }
  const mapping = path.join(config.share, `launch-${process.pid}.json`);
  const launch = `import json,os,pathlib,sys
p=json.loads(sys.stdin.readline())
assert json.loads(pathlib.Path('/etc/atom-fresh-gnome-ci.json').read_text()) == p['identity']
assert os.getuid() == p['identity']['uid']
os.chdir(p['cwd']); os.umask(0o077)
pathlib.Path(p['mapping']).write_text(json.dumps({'pid':os.getpid(),'uid':os.getuid()}))
os.execve('${guestExecutable}', ['${guestExecutable}']+p['args'], p['env'])`;
  const child = spawn("ssh", [...sshArgs(config), `${config.user}@127.0.0.1`, `python3 -c ${quote(launch)}`], { stdio: ["pipe", "pipe", "pipe"] });
  children.add(child);
  child.stdin.end(JSON.stringify({ identity: { uid: config.uid, user: config.user, nonce: config.nonce }, cwd, mapping, args, env: environment }) + "\n");
  child.stdout.pipe(process.stdout);
  // Rewrite only actual inspector endpoint announcements. Each localhost
  // listener forwards bytes over its own authenticated SSH direct channel.
  async function line(text) {
    const match = /^(Debugger|DevTools) listening on ws:\/\/127\.0\.0\.1:(\d+)(\/\S+)\s*$/.exec(text);
    if (!match) { process.stderr.write(text + "\n"); return; }
    const port = Number(match[2]); assert.ok(port > 1024 && port < 65536);
    const server = net.createServer((socket) => {
      const tunnel = spawn("ssh", [...sshArgs(config), "-W", `127.0.0.1:${port}`, `${config.user}@127.0.0.1`], { stdio: ["pipe", "pipe", "pipe"] });
      children.add(tunnel); socket.pipe(tunnel.stdin); tunnel.stdout.pipe(socket);
      tunnel.stderr.on("data", (bytes) => process.stderr.write(bytes));
      tunnel.on("error", (error) => socket.destroy(error));
      tunnel.on("exit", () => { children.delete(tunnel); socket.destroy(); });
      socket.on("error", () => {}); socket.on("close", () => { tunnel.kill("SIGTERM"); });
      tunnel.stdin.on("error", () => {});
    });
    servers.add(server);
    await new Promise((resolve, reject) => { server.once("error", reject); server.listen(0, "127.0.0.1", resolve); });
    process.stderr.write(`${match[1]} listening on ws://127.0.0.1:${server.address().port}${match[3]}\n`);
  }
  let buffer = "", serial = Promise.resolve();
  child.stderr.on("data", (bytes) => {
    buffer += bytes.toString();
    assert.ok(buffer.length < 1024 * 1024, "Unbounded remote stderr line");
    while (buffer.includes("\n")) {
      const index = buffer.indexOf("\n"), current = buffer.slice(0, index); buffer = buffer.slice(index + 1);
      serial = serial.then(() => line(current)).catch((error) => { process.stderr.write(error.message + "\n"); child.kill("SIGTERM"); });
    }
  });
  child.on("error", (error) => { process.stderr.write(error.message + "\n"); process.exitCode = 1; });
  const close = () => { for (const server of servers) server.close(); for (const process of children) process.kill("SIGTERM"); };
  process.on("SIGTERM", close); process.on("SIGINT", close);
  child.on("exit", async (code) => { children.delete(child); await serial; if (buffer) process.stderr.write(buffer); close(); process.exitCode = code ?? 1; });
}

export async function guestTransport(file) {
  const config = await configuration(file);
  assert.ok(!/[\s\n]/.test(process.execPath), "Wrapper requires an unambiguous host Node interpreter path");
  const wrapper = path.join(config.transport, "electron-ssh.mjs");
  await fs.writeFile(wrapper, `#!${process.execPath}\nimport { wrapperMain } from ${JSON.stringify(fileURLToPath(import.meta.url))};\nawait wrapperMain(${JSON.stringify(file)}, process.argv.slice(2));\n`, { mode: 0o700 });
  return {
    session: config.requested_session,
    ozoneArgument: ozoneArgument(config.requested_session),
    async launch(options) {
      return launchNative({ ...options, args: guestDisplayArguments(options.args || [], config.requested_session), executablePath: wrapper });
    },
    async processTree(wrapperPID) {
      assert.ok(Number.isSafeInteger(wrapperPID) && wrapperPID > 0);
      const rows = JSON.parse(remotePython(config, `import json,os,pathlib,subprocess,sys
p=json.loads(sys.stdin.readline()); m=json.loads(pathlib.Path(p['mapping']).read_text()); pid=m['pid']
assert m['uid'] == os.getuid() == p['uid']
assert pathlib.Path('/proc/%s/exe'%pid).resolve() == pathlib.Path('${guestExecutable}')
rows=[]
for line in subprocess.check_output(['ps','-ax','-o','pid=,ppid=,rss=,comm='],text=True).splitlines():
 values=line.split(None,3)
 if len(values)==4: rows.append(dict(pid=int(values[0]),parent_pid=int(values[1]),rss_bytes=int(values[2])*1024,executable=pathlib.Path(values[3]).name,pss_bytes=None))
owned={pid}
while True:
 expanded=owned|{row['pid'] for row in rows if row['parent_pid'] in owned}
 if expanded==owned: break
 owned=expanded
result=[row for row in rows if row['pid'] in owned]
assert all(pathlib.Path('/proc/%s'%row['pid']).stat().st_uid==os.getuid() for row in result)
print(json.dumps(result))`, { mapping: path.join(config.share, `launch-${wrapperPID}.json`), uid: config.uid }));
      return { processes: rows, rss_bytes: rows.reduce((sum, row) => sum + row.rss_bytes, 0), pss_bytes: null };
    },
    async fileDialog({ title, operation, target, root }) {
      assert.ok(["Save A.T.O.M project", "Open A.T.O.M project", "Export project copy", "Save A.T.O.M report", "Add A.T.O.M dataset pack"].includes(title));
      assert.ok(["save", "open", "cancel"].includes(operation));
      assert.equal(await fs.realpath(root), path.join(config.share, "native-surfaces"));
      assert.ok((await fs.realpath(path.dirname(target))).startsWith(root + path.sep));
      const args = ["env", `HOME=/home/${config.user}`, ...Object.entries(config.desktop_environment).map(([key, value]) => `${key}=${value}`),
        "python3", path.join(config.share, "installer/fresh-gnome-file-dialog.py"),
        "--title", title, "--action", operation, "--target", target, "--root", root, "--nonce", config.nonce];
      let receipt;
      let locationObservation;
      try {
        receipt = await runNativeChooser("ssh", [...sshArgs(config), `${config.user}@127.0.0.1`, args.map(quote).join(" ")],
          { title, operation, target }, async () => {
            const driver = path.join(path.dirname(fileURLToPath(import.meta.url)), "fresh-gnome-open-location.py");
            const { observation, ...acknowledgment } = JSON.parse(execFileSync("python3", [driver, "--control", file, "--title", title],
              { encoding: "utf8", timeout: 15_000, maxBuffer: 4096 }));
            assert.ok(Number.isSafeInteger(observation.frames) && observation.frames > 0 && observation.frames <= 120);
            assert.ok([3, 11, 12].includes(observation.layout));
            const expectedLabels = title === "Open A.T.O.M project" ? ["atom", "cancel", "open", "project", "select"] : ["add", "atom", "cancel", "dataset", "pack", "select"];
            assert.deepEqual(Object.keys(observation.labels).sort(), expectedLabels);
            assert.ok(Object.values(observation.labels).every((value) => value === true));
            for (const key of ["select_bounds", "caption_bounds"]) if (observation[key]) {
              const bounds = observation[key];
              assert.ok(Array.isArray(bounds) && bounds.length === 4 && bounds.every(Number.isSafeInteger));
              assert.ok(0 <= bounds[0] && bounds[0] < bounds[2] && bounds[2] <= 1600);
              assert.ok(0 <= bounds[1] && bounds[1] < bounds[3] && bounds[3] <= 1200);
            }
            if (observation.caption_mode !== undefined) assert.equal(observation.caption_mode, 7);
            locationObservation = observation;
            return acknowledgment;
          });
      } catch (error) {
        // Keep the native helper's bounded failure facts, not the SSH command,
        // session environment or private control arguments in public receipts.
        throw new Error(nativeChooserFailure(error));
      }
      return locationObservation ? { ...receipt, native_location_observation: locationObservation } : receipt;
    },
    async captureFailureFrame() {
      const output = path.join(path.dirname(fileURLToPath(import.meta.url)), "../test-results/fresh-gnome-smoke-failure.png");
      const source = path.join(path.dirname(fileURLToPath(import.meta.url)), "fresh-gnome-vm.py");
      return JSON.parse(execFileSync("python3", ["-c", `import importlib.util,json,os,pathlib,stat,sys
from types import SimpleNamespace
p=json.loads(sys.stdin.readline()); directory=pathlib.Path(p['transport']); monitor=directory/'qmp.sock'
assert directory.stat().st_uid==os.getuid() and directory.stat().st_mode&0o777==0o700
assert stat.S_ISSOCK(monitor.lstat().st_mode) and monitor.stat().st_uid==os.getuid()
spec=importlib.util.spec_from_file_location('owned_frame_vm',p['source']); vm=importlib.util.module_from_spec(spec); spec.loader.exec_module(vm)
owner=SimpleNamespace(monitor=monitor)
assert vm.Guest.qmp(owner,'query-name')=={'name':'atom-fresh-gnome-owned'}
frame=directory/'native-failure.ppm'; vm.Guest.qmp(owner,'screendump',{'filename':str(frame)})
from PIL import Image
image=Image.open(frame); assert image.size==(1600,1200)
image.save(p['output'])
print(json.dumps({'captured':True,'scope':'Owned VM passive native failure frame before app cleanup','display_pixels':{'width':1600,'height':1200},'input_requests':0}))`],
        { input: JSON.stringify({ transport: config.transport, output, source }) + "\n", encoding: "utf8", timeout: 15_000, maxBuffer: 4096 }));
    },
    async nativeEnvironment(appPID) {
      assert.ok(Number.isSafeInteger(appPID) && appPID > 0);
      return JSON.parse(remotePython(config, `import json,os,pathlib,sys
from gi.repository import Gio
pid=json.loads(sys.stdin.readline()); process=pathlib.Path('/proc/%s'%pid)
assert process.stat().st_uid==os.getuid()
executable=(process/'exe').resolve(strict=True)
assert str(executable)=='${guestExecutable}' and executable.stat().st_uid==0
libraries=set()
for line in (process/'maps').read_text().splitlines():
 name=pathlib.Path(line.split()[-1]).name
 if name.startswith(('libgtk-','libgdk-')) and '.so' in name: libraries.add(name)
source=Gio.SettingsSchemaSource.get_default(); schemas={}
for name,keys in [('org.gnome.desktop.interface',['font-antialiasing','font-hinting','font-rgba-order']),('org.gnome.settings-daemon.plugins.xsettings',['antialiasing','hinting','rgba-order'])]:
 schema=source.lookup(name,True) if source else None
 schemas[name]={'present':schema is not None,'keys':{key:bool(schema and schema.has_key(key)) for key in keys}}
modules=[]
for major in ['3.0','4.0']:
 root=pathlib.Path('/usr/lib/x86_64-linux-gnu/gtk-'+major)
 for module in root.glob('*/printbackends/*cups*.so'):
  if module.is_file() and module.stat().st_uid==0: modules.append(str(module.relative_to(root.parent)))
print(json.dumps({'loaded_gtk_libraries':sorted(libraries),'schema_key_presence':schemas,'installed_cups_backend_modules':sorted(modules)}))`, appPID));
    },
    async printAction(appPID, action = "cancel") {
      assert.ok(Number.isSafeInteger(appPID) && appPID > 0);
      assert.ok(["cancel", "print"].includes(action));
      remotePython(config, `import json,os,pathlib,sys
pid=json.loads(sys.stdin.readline()); process=pathlib.Path('/proc/%s'%pid)
assert process.stat().st_uid==os.getuid()
executable=(process/'exe').resolve(strict=True)
assert str(executable)=='${guestExecutable}' and executable.stat().st_uid==0`, appPID);
      const driver = path.join(path.dirname(fileURLToPath(import.meta.url)), "fresh-gnome-print-cancel.py");
      return runNativePrint("python3", [driver, "--control", file, "--action", action]);
    },
    async printerState(destination = null) {
      const root = path.join(config.share, "native-surfaces");
      if (destination) assert.ok(path.resolve(destination).startsWith(root + path.sep));
      return JSON.parse(remotePython(config, `import hashlib,json,os,pathlib,subprocess,sys
p=json.loads(sys.stdin.readline()); os.umask(0o077)
assert json.loads(pathlib.Path('/etc/atom-fresh-gnome-ci.json').read_text()) == p['identity']
assert os.getuid() == p['identity']['uid']
def cups(*args):
 return subprocess.run(['lpstat',*args],capture_output=True,text=True,check=True,timeout=10,env={**os.environ,'LC_ALL':'C'}).stdout.strip()
directory=pathlib.Path('/home/atom-ci/PDF')
files=[]
if directory.exists():
 assert not directory.is_symlink() and directory.stat().st_uid==os.getuid()
 for file in directory.iterdir():
  assert not file.is_symlink() and file.is_file() and file.stat().st_uid==os.getuid()
  if file.suffix.lower()=='.pdf': files.append(file)
result={'default':cups('-d'),'all_jobs':cups('-W','all','-o','AtomQualification').splitlines(),'completed_jobs':cups('-W','completed','-o','AtomQualification').splitlines(),'pdf_count':len(files)}
if p['destination']:
 assert len(files)==1 and len(result['completed_jobs'])==1
 root=pathlib.Path(p['root']); destination=pathlib.Path(p['destination'])
 assert root.resolve(strict=True)==root and root.stat().st_uid==os.getuid() and root.stat().st_mode&0o777==0o700
 assert destination.parent.resolve(strict=True)==root and destination.suffix=='.pdf'
 content=files[0].read_bytes(); assert content.startswith(b'%PDF-') and len(content)>0
 with destination.open('xb') as copied: copied.write(content)
 result['pdf']={'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest()}
print(json.dumps(result))`, { identity: { uid: config.uid, user: config.user, nonce: config.nonce }, root, destination }));
    },
    async assertExited(pids) {
      assert.ok(pids.every((pid) => Number.isSafeInteger(pid) && pid > 0));
      remotePython(config, `import json,pathlib,sys,time
pids=json.loads(sys.stdin.readline()); deadline=time.monotonic()+5
while time.monotonic()<deadline:
 if all(not pathlib.Path('/proc/%s'%pid).exists() for pid in pids): sys.exit(0)
 time.sleep(.05)
raise RuntimeError('Qualification-owned guest processes survived shutdown')`, pids);
    },
  };
}
