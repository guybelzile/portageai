# portageai
Portage AI Agents

## Loading organisations and users from JSON

Set `data_directory` in a JSON configuration file. Relative paths are resolved
from the configuration file's directory:

```json
{
  "data_directory": "./organisations"
}
```

Place one JSON file per organisation in that directory. Each file can include
its users:

```json
{
  "name": "Example",
  "namespace_dsn": "example.com",
  "users": [
    {
      "email": "user@example.com"
    }
  ]
}
```

Load the validated Pydantic objects with:

```python
from portageai.organisation import Organisation, User

organisations = Organisation.load_organisations("config.json")
users = User.load_users("config.json")
```
