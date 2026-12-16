import typer
from datetime import datetime
from time import time, sleep
from rich.console import Console

from tiddl.cli.utils.auth.core import load_auth_data, save_auth_data, AuthData
from tiddl.core.auth import AndroidAuthAPI, AuthAPI, AuthClientError

from typing_extensions import Annotated

console = Console()

auth_command = typer.Typer(
    name="auth", help="Manage Tidal authentication.", no_args_is_help=True
)


def _login_android(no_browser: bool = False) -> AuthData:
    """Login through the Android app PKCE flow (unlocks 24-bit Hi-Res)."""
    auth_api = AndroidAuthAPI()
    uri, verifier = auth_api.get_auth_url()

    if not no_browser:
        typer.launch(uri)

    console.print()
    console.print("[bold]1.[/] Open this URL in your browser and log in to Tidal:")
    console.print(uri, style="cyan", soft_wrap=True)
    console.print()
    console.print(
        "[bold]2.[/] After logging in, the browser will redirect to "
        "[cyan]https://tidal.com/android/login/auth?code=...[/]"
    )
    console.print(
        "   The page may look empty or show an error - that is normal."
    )
    console.print(
        "[bold]3.[/] Copy the [bold]full URL[/] from the browser address bar "
        "and paste it below."
    )
    console.print()

    callback_url = typer.prompt("Redirect URL (or just the code)")

    token = auth_api.get_auth(callback_url, verifier)

    if not token.refresh_token:
        raise RuntimeError("Tidal did not return a refresh token.")

    session = auth_api.get_session(token.access_token)

    return AuthData(
        token=token.access_token,
        refresh_token=token.refresh_token,
        expires_at=token.expires_in + int(time()),
        user_id=str(session["userId"]),
        country_code=session["countryCode"],
        auth_method="android",
    )


def _login_device(no_browser: bool = False) -> AuthData:
    """Legacy TV device-code login (max 16-bit FLAC)."""
    auth_api = AuthAPI()
    device_auth = auth_api.get_device_auth()

    uri = f"https://{device_auth.verificationUriComplete}"

    if not no_browser:
        typer.launch(uri)

    console.print(f"Go to '{uri}' and complete authentication!")

    auth_end_at = time() + device_auth.expiresIn

    status_text = "Authenticating..."

    with console.status(status_text) as status:
        while True:
            sleep(device_auth.interval)

            try:
                auth = auth_api.get_auth(device_auth.deviceCode)
                return AuthData(
                    token=auth.access_token,
                    refresh_token=auth.refresh_token,
                    expires_at=auth.expires_in + int(time()),
                    user_id=str(auth.user_id),
                    country_code=auth.user.countryCode,
                    auth_method="device",
                )

            except AuthClientError as e:
                if e.error == "authorization_pending":
                    time_left = auth_end_at - time()
                    minutes, seconds = time_left // 60, int(time_left % 60)
                    status.update(
                        f"{status_text} time left: {minutes:.0f}:{seconds:02d}"
                    )
                    continue

                if e.error == "expired_token":
                    status.console.print(
                        "\n[bold red]Time for authentication has expired."
                    )
                    raise typer.Exit(1)

                status.console.print(f"\n[bold red]Authentication failed: {e}")
                raise typer.Exit(1)


# TODO add context and load auth data from ctx
@auth_command.command(help="Login with your Tidal account.")
def login(
    NO_BROWSER: Annotated[
        bool,
        typer.Option(
            "--no-browser", "-n", help="Do not open browser."
        ),
    ] = False,
    DEVICE: Annotated[
        bool,
        typer.Option(
            "--device",
            help="Use the legacy TV device-code flow (max 16-bit FLAC).",
        ),
    ] = False,
    FORCE: Annotated[
        bool,
        typer.Option(
            "--force", "-f", help="Login again even if already logged in."
        ),
    ] = False,
):
    loaded_auth_data = load_auth_data()
    target_method = "device" if DEVICE else "android"

    if (
        loaded_auth_data.token
        and loaded_auth_data.auth_method == target_method
        and not FORCE
    ):
        console.print("[cyan bold]Already logged in.")
        raise typer.Exit()

    try:
        if DEVICE:
            auth_data = _login_device(no_browser=NO_BROWSER)
        else:
            auth_data = _login_android(no_browser=NO_BROWSER)
    except typer.Exit:
        raise
    except typer.Abort:
        raise
    except AuthClientError as e:
        console.print(f"[bold red]Login failed: {e}")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[bold red]Login failed: {e}")
        raise typer.Exit(1)

    save_auth_data(auth_data)

    if auth_data.auth_method == "android":
        console.print(
            "[bold green]Logged in with the Android client! "
            "24-bit Hi-Res downloads are now enabled."
        )
    else:
        console.print("[bold green]Logged in!")


@auth_command.command(help="Logout and remove token from app.")
def logout(
    force: Annotated[
        bool,
        typer.Option(
            "--force",
            "-f",
            help="Clears local auth data even if the server request fails.",
        ),
    ] = False,
):
    auth_data = load_auth_data()

    # If there's no token, we are effectively already logged out locally
    if not auth_data.token:
        console.print("[yellow]No active session found.")
        return

    try:
        api = AuthAPI()
        api.logout_token(auth_data.token)
        success = True
    except Exception as error:
        console.print(f"[bold red]Logout request failed: {error}")
        success = False

    if not (success or force):
        console.print("[bold yellow]Local session retained. Use --force to override.")
        return

    save_auth_data(AuthData())

    if success:
        console.print("[bold green]Logged out successfully!")
    elif force:
        console.print("[bold green]Token removed!")


@auth_command.command(help="Refreshes your token in app.")
def refresh(
    FORCE: Annotated[
        bool,
        typer.Option(
            "--force", "-f", help="Refresh token even when it is still valid."
        ),
    ] = False,
    EARLY_EXPIRE_TIME: Annotated[
        int,
        typer.Option(
            "--early-expire",
            "-e",
            help="Time to expire the token earlier",
            metavar="seconds",
        ),
    ] = 0,
):
    loaded_auth_data = load_auth_data()

    if loaded_auth_data.refresh_token is None:
        console.print("[bold red]Not logged in.")
        raise typer.Exit()

    if time() < (loaded_auth_data.expires_at - EARLY_EXPIRE_TIME) and not FORCE:
        expiry_time = datetime.fromtimestamp(loaded_auth_data.expires_at)
        remaining = expiry_time - datetime.now()
        hours, remainder = divmod(remaining.seconds, 3600)
        minutes, _ = divmod(remainder, 60)
        console.print(
            f"[green]Auth token expires in {remaining.days}d {hours}h {minutes}m"
        )
        return

    if loaded_auth_data.auth_method == "android":
        auth_api = AndroidAuthAPI()
    else:
        auth_api = AuthAPI()

    try:
        auth_data = auth_api.refresh_token(loaded_auth_data.refresh_token)
    except AuthClientError as e:
        console.print(f"[bold red]Token refresh failed: {e}")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[bold red]Token refresh failed: {e}")
        raise typer.Exit(1)

    loaded_auth_data.token = auth_data.access_token
    loaded_auth_data.expires_at = auth_data.expires_in + int(time())

    if getattr(auth_data, "refresh_token", None):
        loaded_auth_data.refresh_token = auth_data.refresh_token

    save_auth_data(loaded_auth_data)

    console.print("[bold green]Auth token has been refreshed!")
