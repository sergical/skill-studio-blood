#!/usr/bin/env node
// Starts the skill-studio program, which npm installs as a package of its own.
"use strict";

const { spawn, spawnSync } = require("node:child_process");
const os = require("node:os");
const path = require("node:path");
const [[part, version]] = Object.entries(require("../package.json").optionalDependencies);

function find() {
  try {
    return require.resolve(`${part}/bin/skill-studio`);
  } catch {}
}

// npm leaves out an optional package it could not download and says nothing. That happens in the first minutes after a
// release, and npx then keeps the broken install. All of this prints to stderr: stdout is for the program's answer.
function repair() {
  console.error(`skill-studio: ${part}@${version} is missing. Installing it.`);
  const here = path.dirname(__dirname);
  const flags = ["--no-save", "--no-package-lock", "--no-audit", "--no-fund", "--include=optional"];
  // --prefer-online: npm's saved list of versions can be from before the release.
  spawnSync("npm", ["install", ...flags, "--prefer-online", "--fetch-retries=0", `--prefix=${here}`, `${part}@${version}`], {
    cwd: here,
    stdio: ["ignore", 2, 2],
  });
  return find();
}

function start(program) {
  // Not spawnSync: this process must stay awake to pass signals on.
  const child = spawn(program, process.argv.slice(2), { stdio: "inherit" });
  const signals = ["SIGINT", "SIGTERM", "SIGHUP"];
  for (const signal of signals) process.on(signal, () => child.kill(signal));
  child.on("exit", (code, signal) => {
    for (const each of signals) process.removeAllListeners(each);
    process.exitCode = signal ? 128 + os.constants.signals[signal] : code;
    // End by the same signal, so that the caller sees the real cause.
    if (signal) process.kill(process.pid, signal);
  });
}

// Darwin 24 is macOS 15.
if (process.platform !== "darwin" || parseInt(os.release()) < 24) {
  console.error("skill-studio needs a Mac with macOS 15 or later.");
  process.exitCode = 69;
} else {
  const program = find() ?? repair();
  if (program) {
    start(program);
  } else {
    console.error(
      `skill-studio: could not install ${part}@${version}. A version that is only a few minutes old may not be there yet.\n` +
        "Start again in a few minutes, install skill-studio again the way you did, or download it from\n" +
        "https://github.com/sergical/skill-studio/releases/latest",
    );
    process.exitCode = 69;
  }
}
