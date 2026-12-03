#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "MurimGameMode.generated.h"

/** Default game mode configuring AMurimCameraPawn and AMurimPlayerController (§3.5.1). */
UCLASS()
class MURIMGAME_API AMurimGameMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    AMurimGameMode();
};
