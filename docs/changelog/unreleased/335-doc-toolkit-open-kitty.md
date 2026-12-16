---
section: Changed
---

- **The docs site builds on `@open-kitty/doc-toolkit` 0.8.2** (#335), previously `@spec-kitty/doc-toolkit`
  0.6.0. doc-kitty moved to the `open-kitty` organization, and GitHub Packages ties an npm scope to
  its owner, so `site/package.json`, `site/.npmrc`, the site's imports and the docs-site workflow use
  `@open-kitty`. The toolkit moves two minors as well: the 0.7.0 and 0.8.x behavior (sidebar child
  cap, paged hub listings, print mode, PlantUML rendered by the toolkit) applies to the site.
