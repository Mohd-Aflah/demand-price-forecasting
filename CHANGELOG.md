# Changelog

The notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

No release has been tagged yet, so the entries are grouped by the date of the commits. The version in `pyproject.toml` has been 1.0.0 since the first commit.

## [Unreleased]

### Added

- Tests for the model inputs worked out by hand, the ranges of the simple rules, the scores and the profit of a replay, the choice of settings, the first and last moments the cleaning keeps, cancellations, product names, the download, the price study, the command line, the saved model and the service.
- `CHANGELOG.md`, `CONTRIBUTING.md` and `SECURITY.md`.

### Fixed

- Six or more weeks ahead, the model input for the shop's season was read from the wrong weeks in a few training weeks. It now stays empty there. The inputs one to five weeks ahead are the same as before.
- The page wrote a total of exactly −£0.50 as £1. It now writes −£1.

## 2026-12-31

### Changed

- The project has its own look and new pictures.
- The limit about bags and Christmas products in the README says which measure shows a gain and which does not.

## 2026-12-30

### Added

- A research paper about the project, linked from the documentation.

### Changed

- The site was rebuilt as a planning tool with its documentation inside.
- Product groups are sorted by language rules.
- The generated documentation pages are left out of the search for repeated code.
- The TypeScript build cache is kept out of the repository.

## 2026-12-29

### Added

- Data cleaning, forecasts, the backtest and the stock rule.
- The page, and the scores of the held-out weeks.
- The test and publish workflows.
- The measured results in the README and the documentation.
- The project's own address.

### Changed

- The documentation explains the price study and the choice of average.
- The packages the workflows use are pinned, and the hash of every package is checked.
- The page is published as a step of the Measure workflow.
- The measurements were saved three times.
