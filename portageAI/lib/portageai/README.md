# portageai
Portage AI Agents

## Loading organisations and users from JSON

Set `data_directory` in `organisation.json`. Relative paths are resolved from
the configuration file's directory. The configuration file path defaults to
`organisation.json` and can be overridden with the `ORGANISATION_CONFIG_FILE`
environment variable (or a `.env` entry):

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
from portageai.settings import settings

organisations = Organisation.load_organisations(settings.organisation_config_file)
users = User.load_users(settings.organisation_config_file)

organisations[0].write_json("example.json")
users[0].write_json("user.json")
```
