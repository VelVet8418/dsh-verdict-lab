import {realpathSync} from 'node:fs'
import {resolve,sep} from 'node:path'
export let calls = 0
function canonicalPath(path) {
 calls++
	try {
		return realpathSync(path);
	} catch {
		return resolve(path);
	}
}
"use strict";
function prefixes(path, realPath = canonicalPath(path)) {
    const configured = resolve(path) + sep;
    const canonical = realPath + sep;
    return canonical === configured ? [configured] : [configured, canonical];
}
function compileResolution(resolution) {
    const entries = new Map();
    const installationPaths = new Set();
    for (const entry of resolution.entries) {
        const realDir = canonicalPath(entry.packageDir);
        entries.set(entry.name, { ...entry, realDir });
        if (entry.scope === 'installation') {
            for (const prefix of prefixes(entry.packageDir, realDir))
                installationPaths.add(prefix);
        }
    }
    return {
        entries,
        bundlePlugins: new Map((resolution.bundlePlugins ?? []).map(plugin => [plugin.name, plugin.bundleDir])),
        profilesDir: resolution.profilesDir,
        profileDir: resolution.profileDir,
        profilePaths: prefixes(resolution.profilesDir),
        profile: resolution.profileDir === undefined ? [] : prefixes(resolution.profileDir),
        installationPaths: [...installationPaths],
        linkedPaths: resolution.linkedRoots.flatMap(root => prefixes(root.realPath)),
        localPackageNames: new Set(resolution.localPackageNames),
        esmRoutes: new Map(),
        cjsRoutes: new Map(),
    };
}

export { compileResolution }
