// Run from the repository root in Node with the Khronos gltf-validator package.
const io = await import('node:fs/promises')
const { createHash } = await import('node:crypto')
const validator = await import('gltf-validator')
const art = 'ArtSource/Characters/Shuangjin/'
const stage = 'Staging/Characters/Shuangjin/'

async function inspect(directory, expected) {
    const entries = (await io.readdir(stage + directory)).filter(n => n.endsWith('.glb')).sort()
    if (entries.length !== expected) throw Error('Incomplete GLB directory ' + directory)
    const files = []
    for (const file of entries) {
        const bytes = new Uint8Array(await io.readFile(stage + directory + '/' + file))
        const sha256 = createHash('sha256').update(bytes).digest('hex')
        const { issues } = await validator.validateBytes(bytes, { uri: file, format: 'glb', maxIssues: 350 })
        if (issues.numErrors || issues.numWarnings) {
            throw Error(file + ' ' + JSON.stringify(issues.messages.slice(0, 4)))
        }
        files.push({ file, sha256, errors: issues.numErrors, warnings: issues.numWarnings,
            info: issues.numInfos, issues: [...new Set(issues.messages.map(issue => issue.code))] })
    }
    return { validator: 'Khronos glTF Validator', version: validator.version(), files }
}

const reports = [['GLB',24,''], ['HuaYan',1,'HuaYan/']]
for (const [dir, count, folder] of reports) {
    const data = await inspect(dir, count)
    await io.writeFile(art + folder + 'khronos.json',JSON.stringify(data, null, 2) + '\n')
    console.log(dir, data.files.length, 'GLBs clear of errors and warnings')
}
