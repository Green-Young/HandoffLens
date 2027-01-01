This fenced JSON is intentionally fictional. Copy the entire block into HandoffLens.

```json
{
  "schema_version": 1,
  "project": {
    "name": "Example: small notes app (fictional)",
    "commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  },
  "tasks": [
    {
      "id": "T-01",
      "title": "Parser",
      "owner": "Agent A",
      "depends_on": [],
      "required_checks": [
        "unit"
      ]
    },
    {
      "id": "T-02",
      "title": "Offline storage",
      "owner": "Agent B",
      "depends_on": [],
      "required_checks": [
        "unit"
      ]
    },
    {
      "id": "T-03",
      "title": "Keyboard navigation",
      "owner": "Agent C",
      "depends_on": [],
      "required_checks": [
        "unit"
      ]
    },
    {
      "id": "T-04",
      "title": "Integration",
      "owner": "Coordinator",
      "depends_on": [
        "T-01",
        "T-02",
        "T-03"
      ],
      "required_checks": [
        "unit"
      ]
    },
    {
      "id": "T-05",
      "title": "Docs",
      "owner": "Agent D",
      "depends_on": [],
      "required_checks": [
        "docs"
      ]
    }
  ],
  "receipts": [
    {
      "id": "R-01",
      "task_id": "T-01",
      "agent": "Agent A",
      "commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "origin": "self_reported",
      "checks": [
        {
          "name": "unit",
          "exit_code": 0,
          "elapsed_ms": 18,
          "log_sha256": "08e0deaf63773cd6a28f9ed1c43a68dd24a91416ae9ac4be186775701bb83375",
          "argv": [
            "python",
            "-m",
            "unittest"
          ]
        }
      ],
      "reviewer": "Agent QA"
    },
    {
      "id": "R-02",
      "task_id": "T-02",
      "agent": "Agent B",
      "commit": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "origin": "self_reported",
      "checks": [
        {
          "name": "unit",
          "exit_code": 0,
          "elapsed_ms": 18,
          "log_sha256": "08e0deaf63773cd6a28f9ed1c43a68dd24a91416ae9ac4be186775701bb83375",
          "argv": [
            "python",
            "-m",
            "unittest"
          ]
        }
      ],
      "reviewer": "Agent QA"
    },
    {
      "id": "R-03",
      "task_id": "T-03",
      "agent": "Agent C",
      "commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "origin": "self_reported",
      "checks": [
        {
          "name": "unit",
          "exit_code": 1,
          "elapsed_ms": 18,
          "log_sha256": "2bec7d0f72a77d73c7199cc222e596b1607915e63716565cabb555b3b0a74e75",
          "argv": [
            "python",
            "-m",
            "unittest"
          ]
        }
      ],
      "reviewer": "Agent QA"
    },
    {
      "id": "R-04",
      "task_id": "T-04",
      "agent": "Coordinator",
      "commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "origin": "self_reported",
      "checks": [
        {
          "name": "unit",
          "exit_code": 0,
          "elapsed_ms": 18,
          "log_sha256": "08e0deaf63773cd6a28f9ed1c43a68dd24a91416ae9ac4be186775701bb83375",
          "argv": [
            "python",
            "-m",
            "unittest"
          ]
        }
      ],
      "reviewer": "Coordinator"
    }
  ]
}
```
