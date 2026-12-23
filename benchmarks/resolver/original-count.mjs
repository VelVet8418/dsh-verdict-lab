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
function prefixes(path) {
    const configured = resolve(path) + sep;
    const canonical = canonicalPath(path) + sep;
    return canonical === configured ? [configured] : [configured, canonical];
}
function compileResolution(resolution) {
    return {
        entries: new Map(resolution.entries.map(entry => [entry.name, { ...entry, realDir: canonicalPath(entry.packageDir) }])),
        bundlePlugins: new Map((resolution.bundlePlugins ?? []).map(plugin => [plugin.name, plugin.bundleDir])),
        profilesDir: resolution.profilesDir,
        profileDir: resolution.profileDir,
        profilePaths: prefixes(resolution.profilesDir),
        profile: resolution.profileDir === undefined ? [] : prefixes(resolution.profileDir),
        installationPaths: [...new Set(resolution.entries
                .filter(entry => entry.scope === 'installation')
                .flatMap(entry => prefixes(entry.packageDir)))],
        linkedPaths: resolution.linkedRoots.flatMap(root => prefixes(root.realPath)),
        localPackageNames: new Set(resolution.localPackageNames),
        esmRoutes: new Map(),
        cjsRoutes: new Map(),
    };
}

export { compileResolution }
