# OAuth demo

This is a simplified demonstration of the OAuth server-client-resource workflow. In this demonstation, only a server and a client are required, as the server is also the resource provider (access tokens). Refresh tokens are not implemented.

All server and client outputs are color coded in order to simplify the reading and understanding the OAuth workflow.

## How to run

2 consoles are needed:

```console
your_user\Simple OAuth> python auth_server.py
```

```console
your_user\Simple OAuth> python client_app.py
```

Once both are run, go to `http://localhost:9000` and follow the workflow.

## Logging

The workflow is shown in console logs as well as the browser. To understand why, please consider the OAuth workflow:

1) Load client app, request login (redirect to auth_server/login)
2) Send request to auth server with callback uri (pointing to client app). This POST request must contain the instruction "Allow" for the app, coming from the user themselves
3) Auth server replies with a code and state
4) The user then posts these to the client app
5) The client app communicates with the auth server to retrieve an access token based on the code and the resource that is protected behind access tokens

The first 4 steps will be shown in the console, as they contain all the communication between server and client / client app.

The 5th step is shown on the browser for 2 important reasons:

1) The access token is never shared with the user over the network for security reasons. It stays at the client_app side
2) To represent that once we have send the access code (not token yet) to the client_app, we don't need to do something more. Client app now has access to processes and data on our behalf and can communicate indipendently given only instructions from the user