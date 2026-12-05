(() => {
  const repository = document.documentElement.dataset.githubRepository || '';
  const download = document.getElementById('download');
  const source = document.getElementById('source');
  const sourceNav = document.getElementById('source-nav');
  const footer = document.getElementById('source-footer');
  const note = document.getElementById('release-note');
  if (!repository || repository.includes('YOUR_GITHUB_OWNER')) {
    download.textContent = 'Release not configured yet';
    download.setAttribute('aria-disabled', 'true');
    note.textContent = 'Before publishing this page, set data-github-repository in website/index.html to the public GitHub owner/repository.';
    return;
  }
  const repositoryUrl = `https://github.com/${repository}`;
  source.href = repositoryUrl;
  sourceNav.href = repositoryUrl;
  footer.href = repositoryUrl;
  fetch(new URL('update-manifest.json', window.location.href), { cache: 'no-store' })
    .then(response => {
      if (!response.ok) throw new Error(`Release manifest request failed (${response.status})`);
      return response.json();
    })
    .then(manifest => {
      if (manifest.schema_version !== 1 || !Array.isArray(manifest.releases)) {
        throw new Error('The published release manifest has an unsupported format.');
      }
      const requiredAssets = [
        'PFA-Setup-x64.exe',
        'PFA-Windows-x64.zip',
        'SHA256SUMS.txt',
        'Update-PFA-Portable.ps1',
        'BUILD-INFO.json'
      ];
      const release = manifest.releases.find(item =>
        !item.draft &&
        requiredAssets.every(name => (item.assets || []).some(asset => asset.name === name))
      );
      if (!release) throw new Error('No complete published Windows release is available yet.');
      const asset = (release.assets || []).find(item => item.name === 'PFA-Setup-x64.exe');
      download.href = asset.browser_download_url;
      download.removeAttribute('aria-disabled');
      download.textContent = `Install for Windows · ${release.tag_name}`;
      const channel = release.prerelease ? ' · Pre-release' : '';
      note.textContent = `${release.name || release.tag_name}${channel} · ${new Date(release.published_at).toLocaleDateString()} · Windows x64 setup · SHA-256 published with the release`;
    })
    .catch(error => {
      download.textContent = 'No verified release available';
      download.setAttribute('aria-disabled', 'true');
      note.textContent = `${error.message}. Download links activate only after a published release includes the verified Windows asset.`;
    });
})();
