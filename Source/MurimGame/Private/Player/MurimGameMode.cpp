#include "Player/MurimGameMode.h"

#include "Camera/MurimCameraPawn.h"
#include "Player/MurimPlayerController.h"

AMurimGameMode::AMurimGameMode()
{
    DefaultPawnClass = AMurimCameraPawn::StaticClass();
    PlayerControllerClass = AMurimPlayerController::StaticClass();
}
