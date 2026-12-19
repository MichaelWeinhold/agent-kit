# The repository page

What GitHub shows around the README: the description and topics, the tabs, private
vulnerability reporting, a Release for each tag, and the social preview. In this
repository alone; a repository that takes the kit makes none of this. → ADR 0010.

Run each block from a clone of this repository.

```bash
repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
```

## 1. Set the description and the topics

```bash
gh repo edit "$repo" \
  --description "One workflow for coding agents — instruction files, skills, guards and CI gates — that each repository takes as a pinned, checked copy." \
  --add-topic ai-agents,claude-code,agentic-workflow,developer-tools,github-actions,python
```

**Check:** `gh repo view "$repo" --json description,repositoryTopics` prints the
description and all six topics.

## 2. Turn off the empty tabs

```bash
gh repo edit "$repo" --enable-wiki=false --enable-projects=false
```

**Check:** `gh api "repos/$repo" --jq '[.has_wiki, .has_projects]'` prints
`[false,false]`.

## 3. Turn on private vulnerability reporting

`SECURITY.md` sends a report there.

```bash
gh api --method PUT "repos/$repo/private-vulnerability-reporting"
```

**Check:** `gh api "repos/$repo/private-vulnerability-reporting"` prints
`{"enabled":true}`.

## 4. Give each tag a Release

The notes are GitHub's list of the pull requests merged since the tag before.
`production.yml` cuts a tag and no Release, so run this for every new tag, with the tag
before it as the start.

```bash
gh release create v0.1.0 --repo "$repo" --verify-tag --title v0.1.0 --generate-notes
gh release create v0.2.0 --repo "$repo" --verify-tag --title v0.2.0 --generate-notes \
  --notes-start-tag v0.1.0
gh release create v0.3.0 --repo "$repo" --verify-tag --title v0.3.0 --generate-notes \
  --notes-start-tag v0.2.0 --latest
```

**Check:** `gh release list --repo "$repo"` prints one row per tag, and the newest is
`Latest`.

## 5. Upload the social preview

The image is `docs/assets/social-preview.png`, 1280 × 640, rendered from
`docs/assets/social-preview.svg`. GitHub has no API call for it, so it is uploaded by hand:
*Settings → General → Social preview → Edit → Upload an image*.

To render it again after a change to the SVG, on macOS:

```bash
out=$(mktemp -d)
qlmanage -t -s 1280 -o "$out" docs/assets/social-preview.svg > /dev/null
magick "$out/social-preview.svg.png" -crop 1280x640+0+0 +repage -strip \
  docs/assets/social-preview.png
```

Quick Look draws the SVG at its `width` of 768 and scales it to 1280, so keep that
`width` and the `viewBox` of 1280 × 640.

**Check:** `gh api graphql -f query="{ repository(owner: \"${repo%/*}\", name:
\"${repo#*/}\") { usesCustomOpenGraphImage } }"` prints `true`.

## Undo

```bash
gh repo edit "$repo" --remove-topic ai-agents,claude-code,agentic-workflow,developer-tools,github-actions,python
gh repo edit "$repo" --enable-wiki=true --enable-projects=true
gh api --method DELETE "repos/$repo/private-vulnerability-reporting"
gh release delete <tag> --repo "$repo" --yes
```

`gh release delete` without `--cleanup-tag` keeps the tag. The social preview is removed
under *Settings → General → Social preview → Edit → Remove*. The description before step
1 read: "One shared agent workflow — instruction files, skills, guards and CI gates — that
each project takes as a pinned, checked copy."
