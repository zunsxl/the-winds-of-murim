#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "MurimCultivationTypes.h"
#include "MurimCultivationSaveGame.generated.h"

/** One path on disk. The same fields as FMurimCultivationPathState. */
USTRUCT()
struct FMurimCultivationPathSave
{
	GENERATED_BODY()

	UPROPERTY()
	int32 StagesEntered = 0;
	UPROPERTY()
	int32 Effort = 0;
	UPROPERTY()
	uint8 DemonstratedDepth = 0;
	UPROPERTY()
	double Reserve = 0.0;
	UPROPERTY()
	double InjuryHoursLeft = 0.0;
	UPROPERTY()
	int32 TrialsBegun = 0;
	UPROPERTY()
	bool bTrialActive = false;
	UPROPERTY()
	uint8 Method = 0;
	UPROPERTY()
	int32 ReattunementLeft = 0;
	UPROPERTY()
	int32 ReattunementSpan = 0;
	UPROPERTY()
	uint8 NextMethod = 0;
	UPROPERTY()
	uint8 NextCatalyst = 0;
	UPROPERTY()
	double ChangeHoursLeft = 0.0;
	UPROPERTY()
	double Stagnation = 0.0;
};

/** One method on disk. The same fields as FMurimKnownMethod. */
USTRUCT()
struct FMurimKnownMethodSave
{
	GENERATED_BODY()

	UPROPERTY()
	bool bKnown = false;
	UPROPERTY()
	bool bAttunedBefore = false;
	UPROPERTY()
	TArray<uint8> Absorbed; // Three, by the grade it evolved from
};

/**
 * The three paths of one cultivator on disk. It carries plain values, and the model judges them when they return.
 * The file ends in a checksum, because the engine can crash on a save that was cut short.
 */
UCLASS()
class MURIMGAME_API UMurimCultivationSaveGame : public USaveGame
{
	GENERATED_BODY()

public:
	void Write(const FMurimCultivationState& State);
	/** False if the number of paths, methods, absorbed catalysts or catalysts met is wrong. */
	bool Read(FMurimCultivationState& OutState) const;

	bool WriteToSlot(const FString& SlotName);
	/** Null for a missing or damaged file and for any other kind of save. */
	static const UMurimCultivationSaveGame* ReadFromSlot(const FString& SlotName);

	UPROPERTY()
	int32 SchemaVersion = 0;
	UPROPERTY()
	TArray<FMurimCultivationPathSave> Paths; // Body, Essence, Soul
	UPROPERTY()
	TArray<FMurimKnownMethodSave> Methods; // By EMurimCultivationMethod, less one
	UPROPERTY()
	TArray<bool> CatalystsMet; // By EMurimEvolutionCatalyst, less one
	UPROPERTY()
	double DaoHeart = 0.0;
};
