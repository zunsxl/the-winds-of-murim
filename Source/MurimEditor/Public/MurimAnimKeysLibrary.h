#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "MurimAnimKeysLibrary.generated.h"

class UAnimSequence;

/** Fewer source keys for clips that are written by code (tools/ue_import/import_resident_moves.py). */
UCLASS()
class MURIMEDITOR_API UMurimAnimKeysLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/**
	 * Drops every key that a straight line between its neighbours gives back within the tolerance, channel by channel. X is
	 * for places in cm and Y for angles in degrees. Soft holds for bone tracks whose name starts with Prefix and Others for the
	 * rest. A tolerance of zero leaves tracks alone. A channel that stays within its tolerance keeps one value. The clip keeps
	 * its length and frame rate, and both the editor and the compression read all frames as before. Call it once, inside a
	 * bracket of the clip's controller, after all keys were set. An unthinned key takes 32 bytes in each of six channels.
	 * @return the number of keys left in the thinned channels, or -1 when a tolerance is negative or the clip does not hold its
	 * keys in a movie scene.
	 */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|Animation")
	static int32 ThinBoneKeys(UAnimSequence* Clip, const FString& Prefix, FVector2D Soft, FVector2D Others);
};
