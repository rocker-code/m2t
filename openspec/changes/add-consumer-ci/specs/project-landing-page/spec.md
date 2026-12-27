# Spec Delta

## ADDED Requirements

### Requirement: Localized consumer CI links
The features section SHALL provide a static CI resource block in all 16 supported locales. It SHALL link to the English guide and the single versioned YAML with translated visible copy, accessible link names and accurate validation status. Existing prompts, navigation and layout SHALL be preserved.

#### Scenario: Discover the workflow without scripts
- **WHEN** a reader opens any supported page with JavaScript disabled
- **THEN** both links use that page's language and open the same respective guide and YAML destinations as the README
- **AND** each translation is present before fallback

#### Scenario: Keyboard navigation in each locale
- **WHEN** readers tab to and activate the links on desktop or mobile
- **THEN** both links have visible keyboard focus and their labels wrap without clipping or horizontal scrolling
- **AND** Arabic and Hebrew preserve right-to-left layout and reading order with left-to-right technical literals
