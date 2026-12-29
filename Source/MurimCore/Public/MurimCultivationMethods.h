#pragma once

#include "MurimCultivationTypes.h"

/** What a trait is good at. */
enum class EMurimTraitNature : uint8
{
	Sustained = 0, // Arts that are held drain less
	Burst = 1      // Arts that are paid for once cost less
};

/** The mark a method carries from its lineage, or from what it met on the way up. */
struct MURIMCORE_API FMurimMethodTrait
{
	const TCHAR* Name = TEXT("");
	EMurimTraitNature Nature = EMurimTraitNature::Sustained;
};

struct MURIMCORE_API FMurimMethodEntry
{
	EMurimCultivationMethod Method = EMurimCultivationMethod::None;
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	EMurimMethodStyle Style = EMurimMethodStyle::Orthodox;
	EMurimMethodGrade StartGrade = EMurimMethodGrade::Common;
	const TCHAR* Name = TEXT("");
	FMurimMethodTrait LineageTrait; // Only a method that starts at Sect has one
};

struct MURIMCORE_API FMurimCatalystEntry
{
	EMurimEvolutionCatalyst Catalyst = EMurimEvolutionCatalyst::None;
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	EMurimMethodGrade From = EMurimMethodGrade::Common; // The step it serves. The method leaves this grade
	const TCHAR* Experience = TEXT("");
	FMurimMethodTrait Trait; // What the method gains
};

/**
 * The starter catalog (docs/specs/p2-2-cultivation-methods.md). Names and kinds are fixed here. Every number is in
 * FMurimCultivationMethodConfig.
 */
namespace MurimCultivation
{
/** Null for None and for anything outside the catalog. */
MURIMCORE_API const FMurimMethodEntry* FindMethod(EMurimCultivationMethod Method);
MURIMCORE_API const FMurimCatalystEntry* FindCatalyst(EMurimEvolutionCatalyst Catalyst);

MURIMCORE_API const TCHAR* GetGradeName(EMurimMethodGrade Grade);
MURIMCORE_API const TCHAR* GetStyleName(EMurimMethodStyle Style);
} // namespace MurimCultivation
